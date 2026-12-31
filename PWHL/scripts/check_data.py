"""
Last check before the daily update publishes. Stdlib only.

Run from the repo root after every builder:
  python PWHL/scripts/check_data.py

Exits 1 when the data is incomplete, sources disagree, or a file suddenly
shrank. The workflow then skips its commit, so the last good version stays
live and the run shows as failed. "Before" always means the committed (HEAD)
version of a file.

Preseason is left out of the score and points comparisons: the league's own
player logs are incomplete for some of those games.
"""

import csv
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pwhl_schedule import start_time  # noqa: E402
from pwhl_stats import latest_clubs, latest_numbers  # noqa: E402

DATA = Path("PWHL/data")

# The feeds update minutes apart, so one corrected assist can differ for a day.
# Up to this many differences are reported as a warning; more stops the publish.
SMALL_DIFFERENCES = 3
MIN_SIZE_KEPT = 0.7      # a file may not fall below 70% of its published size
MIN_ROWS_KEPT = 0.99     # raw history only grows; allow a few removed rows
MIN_READABLE = 0.8       # share of shots whose on-ice player lists can be read
MIN_MAPPED = 0.9         # share of a season's players with a place on the origins map
OVERDUE_DAYS = 3
LINES_AFTER_GAMES = 60   # by then every club has a trio and pair over the minimum

# Raw tables where losing rows means losing history.
HISTORY = ("pwhl_player_game_logs.csv", "pwhl_player_season_stats.csv", "pwhl_game_summaries.csv",
           "pwhl_players_info.csv", "pwhl_team_rosters.csv", "pwhl_season_game_ids.csv")
SLOTS = ("one", "two", "three", "four", "five")


def blank(v):
    return v in (None, "", "NA")


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def true(v):
    return str(v).upper() in ("TRUE", "1")


class Report:
    def __init__(self):
        self.failures, self.warnings, self.passed = [], [], []

    def expect(self, name, problems, allowed=0):
        """problems is a list of readable strings; empty means the check passed."""
        if not problems:
            self.passed.append(name)
            return
        text = f"{name}: {len(problems)} problem(s). " + "; ".join(problems[:5])
        (self.warnings if len(problems) <= allowed else self.failures).append(text)

    def warn(self, name, problems):
        self.expect(name, problems, allowed=len(problems))


def load(data_dir):
    def rows(name):
        with (data_dir / name).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    csv.field_size_limit(10 ** 9)
    return {"games": rows("pwhl_season_game_ids.csv"), "seasons": rows("pwhl_seasons.csv"),
            "teams": rows("pwhl_teams.csv"), "summaries": rows("pwhl_game_summaries.csv"),
            "logs": rows("pwhl_player_game_logs.csv"), "stats": rows("pwhl_player_season_stats.csv"),
            "rosters": rows("pwhl_team_rosters.csv"), "info": rows("pwhl_players_info.csv"),
            "pbp": rows("pwhl_pbp.csv") if (data_dir / "pwhl_pbp.csv").exists() else []}


# ---- 1. Complete ----------------------------------------------------------

def check_complete(d, rep, today):
    final = {g["game_id"]: g for g in d["games"] if true(g["is_final"])}
    clubs_logged = defaultdict(set)
    for r in d["logs"]:
        clubs_logged[r["game_id"]].add(r["player_team"])
    summarised = {s["game_id"] for s in d["summaries"] if true(s.get("is_final"))}
    played = {r["game_id"] for r in d["pbp"]}
    label = lambda g: f"game {g} ({final[g]['date_played']})"
    rep.expect("Every finished game has a summary", [label(g) for g in final if g not in summarised])
    rep.expect("Every finished game has player stats for both clubs",
               [label(g) for g in final if len(clubs_logged[g]) < 2])
    rep.expect("Every finished game has play-by-play", [label(g) for g in final if g not in played])
    late = (today - timedelta(days=OVERDUE_DAYS)).isoformat()
    rep.warn("No past game is still waiting for a result",
             [f"game {g['game_id']} ({g['date_played']})" for g in d["games"]
              if not true(g["is_final"]) and not blank(g["date_played"]) and g["date_played"] < late])


def check_on_ice(d, rep):
    """Catches player lists saved as one number (6,12,18 -> 61218)."""
    shots, readable, joined = Counter(), Counter(), set()
    season = {g["game_id"]: g["season_id"] for g in d["games"]}
    for r in d["pbp"]:
        for side in ("on_ice_home", "on_ice_away"):
            v = r.get(side) or ""
            if len(v) > 4 and "," not in v:
                joined.add(r["game_id"])
        if r["event"] == "shot":
            sid = season.get(r["game_id"])
            shots[sid] += 1
            readable[sid] += all("," in (r.get(s) or "") for s in ("on_ice_home", "on_ice_away"))
    rep.expect("On-ice player lists are not run together", [f"game {g}" for g in sorted(joined, key=int)])
    current = max(shots, key=lambda s: int(s or 0), default=None)
    if current:
        share = readable[current] / shots[current]
        rep.expect("On-ice player lists are readable this season",
                   [] if share >= MIN_READABLE else [f"only {share:.0%} of shots"])


# ---- 2. Sources agree -----------------------------------------------------

def check_agreement(d, rep):
    counted = {s["season_id"] for s in d["seasons"] if s["career"] == "1" or s["playoff"] == "1"}
    games = {g["game_id"]: g for g in d["games"] if true(g["is_final"]) and g["season_id"] in counted}
    name = {p["player_id"]: p["player_name"] for p in d["info"]}

    seen = Counter((r["game_id"], r["player_id"]) for r in d["logs"])
    rep.expect("No player is counted twice in a game",
               [f"{name.get(p, p)} in game {g}" for (g, p), n in seen.items() if n > 1])

    # Goals and assists by player: official game logs against each goal's own record.
    pbp_goals, pbp_assists, pbp_total = Counter(), Counter(), Counter()
    crowded = []
    for r in d["pbp"]:
        if r["event"] != "goal":
            continue
        g = r["game_id"]
        pbp_total[g] += 1
        pbp_goals[(g, r["player_id"])] += 1
        for c in ("player_two_id", "player_three_id"):
            if not blank(r[c]):
                pbp_assists[(g, r[c])] += 1
        plus = [r[f"plus_player_{s}_id"] for s in SLOTS if not blank(r[f"plus_player_{s}_id"])]
        minus = [r[f"minus_player_{s}_id"] for s in SLOTS if not blank(r[f"minus_player_{s}_id"])]
        if len(set(plus + minus)) != len(plus + minus):
            crowded.append(f"game {g} at {r['time_of_period']} of period {r['period_of_game']}")
    rep.expect("No player is credited twice on one goal", crowded)

    log_total, wrong = Counter(), []
    for r in d["logs"]:
        g, k = r["game_id"], (r["game_id"], r["player_id"])
        log_total[g] += num(r["goals"])
        if g not in games or not d["pbp"]:
            continue
        for stat, count in (("goals", pbp_goals[k]), ("assists", pbp_assists[k])):
            if num(r[stat]) != count:
                wrong.append(f"{name.get(k[1], k[1])} game {g}: {num(r[stat]):.0f} {stat} in the log, {count} in play-by-play")
        if num(r["goals"]) + num(r["assists"]) != num(r["points"]):
            wrong.append(f"{name.get(k[1], k[1])} game {g}: points are not goals plus assists")
    rep.expect("Goals and assists match the play-by-play", wrong, SMALL_DIFFERENCES)

    # Final scores. A shootout win adds one goal nobody scored.
    scores = {s["game_id"]: num(s["home_score"]) + num(s["visitor_score"]) for s in d["summaries"]}
    wrong = []
    for g, row in games.items():
        extra = 1 if "SO" in row["game_status"].upper() else 0
        want = num(row["home_score"]) + num(row["visiting_score"])
        found = {"player logs": log_total[g] + extra, "summary": scores.get(g)}
        if d["pbp"]:
            found["play-by-play"] = pbp_total[g] + extra
        wrong += [f"game {g}: final score has {want:.0f} goals, {src} {n}" for src, n in found.items() if n != want]
    rep.expect("Goals add up to the final score", wrong)

    # Season totals must equal the games behind them, so a traded player's
    # clubs are neither dropped nor counted twice.
    from_logs = defaultdict(lambda: [0, 0, 0])
    for r in d["logs"]:
        t = from_logs[(r["season_id"], r["player_id"])]
        t[0] += num(r["goals"]); t[1] += num(r["assists"]); t[2] += num(r["points"])
    from_stats, clubs_seen = defaultdict(lambda: [0, 0, 0]), set()
    for r in d["stats"]:
        key = (r["season_id"], r["player_id"], r["team_code"])
        if r["season_name"] == "Total" or blank(r["team_code"]) or key in clubs_seen:
            continue
        clubs_seen.add(key)
        t = from_stats[key[:2]]
        t[0] += num(r["goals"]); t[1] += num(r["assists"]); t[2] += num(r["points"])
    rep.expect("Season totals match the games behind them",
               [f"{name.get(p, p)} season {s}: {from_stats[(s, p)]} against {v} from games"
                for (s, p), v in from_logs.items()
                if s in counted and (s, p) in from_stats and from_stats[(s, p)] != v], SMALL_DIFFERENCES)


def check_players(d, rep, json_dir):
    clubs = latest_clubs(d["seasons"], d["teams"], d["rosters"], d["logs"])
    numbers = latest_numbers(d["seasons"], d["teams"], d["rosters"], clubs)
    index = {p["id"]: p for p in json.loads((json_dir / "pwhl_players_index.json").read_text(encoding="utf-8"))}
    wrong = []
    for path in (json_dir / "players").glob("*.json"):
        p = json.loads(path.read_text(encoding="utf-8"))
        pid = p["player_id"]
        if pid in clubs and not p["team"] == clubs[pid] == (index.get(pid) or {}).get("team"):
            wrong.append(f"{p['name']}: page says {p['team']}, roster says {clubs[pid]}")
        if pid in numbers and str(p["number"]) != numbers[pid]:
            wrong.append(f"{p['name']}: page says #{p['number']}, roster says #{numbers[pid]}")
    rep.expect("Clubs and jersey numbers match the rosters", wrong)


def check_lines(d, rep, json_dir):
    lines = json.loads((json_dir / "pwhl_lines.json").read_text(encoding="utf-8"))["by_season"]
    code = {(t["season_id"], t["team_id"]): t["team_code"] for t in d["teams"]}
    regular = {s["season_id"] for s in d["seasons"] if s["career"] == "1" and s["playoff"] == "0"}
    scored, allowed, n = Counter(), Counter(), Counter()
    clubs = defaultdict(set)
    for g in d["games"]:
        if not true(g["is_final"]):
            continue
        sid = g["season_id"]
        n[sid] += 1
        h, a = code.get((sid, g["home_team_id"])), code.get((sid, g["visiting_team_id"]))
        clubs[sid] |= {h, a}
        scored[(sid, h)] += num(g["home_score"]); allowed[(sid, h)] += num(g["visiting_score"])
        scored[(sid, a)] += num(g["visiting_score"]); allowed[(sid, a)] += num(g["home_score"])
    rep.expect("Every club has line combinations",
               [f"{c} in season {sid}" for sid in sorted(regular) if n[sid] >= LINES_AFTER_GAMES
                for c in sorted(clubs[sid], key=str)
                if not all((lines.get(sid, {}).get(c) or {}).get(k) for k in ("trios", "pairs"))])
    # One trio and one pair are on the ice for a goal. If the line before and
    # the line after a change both got credit, these sums would run over.
    wrong = []
    for sid, teams in lines.items():
        for c, kinds in teams.items():
            for kind, units in kinds.items():
                gf, ga = sum(u["gf"] for u in units), sum(u["ga"] for u in units)
                if gf > scored[(sid, c)] or ga > allowed[(sid, c)]:
                    wrong.append(f"{c} {kind} in season {sid}")
    rep.expect("Lines are not credited with more goals than the club had", wrong)


# ---- 3. Nothing shrank ----------------------------------------------------

def published_sizes():
    out = subprocess.run(["git", "ls-tree", "-r", "-l", "-z", "HEAD", DATA.as_posix()],
                         capture_output=True, check=True).stdout.decode("utf-8")
    sizes = {}
    for entry in filter(None, out.split("\0")):
        meta, path = entry.split("\t", 1)
        sizes[path] = int(meta.split()[3])
    return sizes


def published_text(path):
    out = subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True, check=True).stdout
    return out.decode("utf-8-sig")


def published_rows(path):
    return sum(1 for _ in csv.reader(published_text(path).splitlines()))


def check_places(rep, players_before, players_now, known):
    """The feed can reformat a birthplace, which drops that player off the maps."""
    was = {p["player_id"] for p in players_before if p["birthplace"] in known}
    rep.expect("No player dropped off the hometown map",
               [f"{p['player_name']} ({p['birthplace']})" for p in players_now
                if p["player_id"] in was and p["birthplace"] not in known])


def check_shrink(rep, sizes, rows_before):
    shrunk = []
    for path, before in sizes.items():
        p = Path(path)
        if not p.exists():
            shrunk.append(f"{p.name} is gone")
            continue
        # Compare without line endings, which differ between Windows and git.
        after = len(p.read_bytes().replace(b"\r\n", b"\n"))
        if before > 500 and after < before * MIN_SIZE_KEPT:
            shrunk.append(f"{p.name} fell from {before:,} to {after:,} bytes")
    rep.expect("No published file suddenly shrank", shrunk)
    lost = []
    for name in HISTORY:
        path = (DATA / name).as_posix()
        if path not in sizes or not Path(path).exists():
            continue
        before = rows_before(path)
        with open(path, encoding="utf-8-sig", newline="") as f:
            after = sum(1 for _ in csv.reader(f))
        if after < before * MIN_ROWS_KEPT:
            lost.append(f"{name} went from {before:,} to {after:,} rows")
    rep.expect("No past records were lost", lost)


def check_origins_map(d, rep, json_dir):
    regular = [s for s in d["seasons"] if s["career"] == "1" and s["playoff"] == "0"]
    played = defaultdict(set)
    for r in d["logs"]:
        played[r["season_id"]].add(r["player_id"])
    seasons = json.loads((json_dir / "pwhl_origins_map.json").read_text(encoding="utf-8"))["seasons"]
    wrong = []
    for s in regular:
        n = len(played[s["season_id"]])
        if not n:
            continue
        m = seasons.get(s["season_id"])
        if not m or m["players"] != n:
            wrong.append(f"{s['season_name']} has {m['players'] if m else 0} of {n} players")
        elif sum(p["count"] for p in m["places"] if p["coordinates"]) < n * MIN_MAPPED:
            wrong.append(f"{s['season_name']} has too few players located")
    rep.expect("Every season is on the origins map", wrong)


def check_replay(d, rep, json_dir):
    """Warns only: an old replay is still right, just missing the latest games."""
    seasons = json.loads((json_dir / "pwhl_season_recap.json").read_text(encoding="utf-8"))["seasons"]
    behind = []
    for s in d["seasons"]:
        if s["career"] != "1" or s["playoff"] == "1":
            continue
        played = {g["date_played"] for g in d["games"] if g["season_id"] == s["season_id"] and true(g["is_final"])}
        shown = [day["date"] for day in (seasons.get(s["season_id"]) or {}).get("days", [])]
        if played and (not shown or shown[-1] < max(played)):
            behind.append(f"{s['season_name']} stops at {shown[-1] if shown else 'nothing'}, games run to {max(played)}")
    rep.warn("Season replay includes the latest games", behind)


def check_games(d, rep, json_dir):
    """Warns only: a missing page says so to the reader, and the rest is still right."""
    wrong = []
    for g in d["games"]:
        if not true(g["is_final"]):
            continue
        path = json_dir / "games" / f"{g['game_id']}.json"
        if not path.exists():
            wrong.append(f"game {g['game_id']} ({g['date_played']}) has no page")
            continue
        final = json.loads(path.read_text(encoding="utf-8"))["final"]
        if final != [int(num(g["visiting_score"])), int(num(g["home_score"]))]:
            wrong.append(f"game {g['game_id']} ({g['date_played']}) shows an old score")
    rep.warn("Every finished game has an up-to-date page", wrong)


def check_quiz(rep, json_dir, today):
    """Warns only: the page falls back to the newest quiz it has."""
    path = json_dir / "pwhl_quiz.json"
    days = json.loads(path.read_text(encoding="utf-8"))["days"] if path.exists() else {}
    wrong = []
    for ahead in range(3):
        day = (today + timedelta(days=ahead)).isoformat()
        quiz = days.get(day, [])
        if len(quiz) != 5:
            wrong.append(f"{day} has {len(quiz)} of 5 questions")
        wrong += [f"{day} has a broken question: {q['text']}" for q in quiz
                  if not 0 <= q["answer"] < len(q["options"]) or len(set(q["options"])) != len(q["options"])]
    rep.warn("The daily quiz is ready for the next days", wrong)


def check_calendars(d, rep, folder, today):
    """Warns only: a calendar that is a day old is better than no update."""
    newest = max((s for s in d["seasons"] if s["career"] == "1" and s["playoff"] != "1"), key=lambda s: s["start_date"])
    path = folder / "all.ics"
    text = path.read_text(encoding="utf-8").replace("\r\n ", "") if path.exists() else ""
    wrong = []
    for g in d["games"]:
        if g["season_id"] != newest["season_id"] or true(g["is_final"]) or g["date_played"] <= today.isoformat():
            continue
        label, start = f"game {g['game_id']} ({g['date_played']})", start_time(g)
        if start is None and g["game_status"] != "TBD":
            wrong.append(f"{label} has a start time that can't be read: {g['game_status']}")
        event = text.partition(f"UID:pwhl-{g['game_id']}@")[2].partition("END:VEVENT")[0]
        when = f"DTSTART:{start:%Y%m%dT%H%M%SZ}" if start else f"DTSTART;VALUE=DATE:{g['date_played'].replace('-', '')}"
        if when not in event:
            wrong.append(f"{label} is missing or has an old time in the calendar")
    rep.warn("Calendars have every coming game at the right time", wrong)


def main():
    rep = Report()
    d = load(DATA)
    check_complete(d, rep, date.today())
    check_on_ice(d, rep)
    check_agreement(d, rep)
    check_players(d, rep, DATA / "json")
    check_lines(d, rep, DATA / "json")
    check_origins_map(d, rep, DATA / "json")
    check_replay(d, rep, DATA / "json")
    check_games(d, rep, DATA / "json")
    check_calendars(d, rep, DATA / "calendars", date.today())
    check_quiz(rep, DATA / "json", date.today())
    check_shrink(rep, published_sizes(), published_rows)
    known = json.loads((DATA / "json" / "pwhl_birthplace_coordinates.json").read_text(encoding="utf-8"))["locations"]
    before = published_text((DATA / "pwhl_players_info.csv").as_posix())
    check_places(rep, list(csv.DictReader(before.splitlines())), d["info"], known)

    lines = [f"PASS  {t}" for t in rep.passed] + [f"WARN  {t}" for t in rep.warnings] \
        + [f"STOP  {t}" for t in rep.failures]
    lines.append("Not safe to publish: the live site keeps the last good version."
                 if rep.failures else "Safe to publish.")
    print("\n".join(lines))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## PWHL data check\n\n" + "\n".join(f"- {re.sub(r'  +', ' ', t)}" for t in lines) + "\n")
    return 1 if rep.failures else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
