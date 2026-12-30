"""Build career-quirk lists for players.html.

Output: PWHL/data/json/pwhl_career_quirks.json
Scope: regular-season and playoff games (preseason excluded), deduplicated by
(season, game, player) because the feed repeats some stat lines. A player
"belongs" to a club by the team id on their game-log row.
"""

import csv
import json
import statistics
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
OUT = DATA / "json" / "pwhl_career_quirks.json"
LAYOFF_MIN_DAYS = 400  # a normal off-season is ~150-250 days


def rows(name):
    with (DATA / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def parse_date(text):
    try:
        y, m, d = (int(x) for x in text.split("-"))
        return date(y, m, d)
    except (ValueError, AttributeError):
        return None


def main():
    seasons = {r["season_id"]: r for r in rows("pwhl_seasons.csv")}
    career = {sid for sid, s in seasons.items() if s["career"] == "1"}
    regular = sorted((sid for sid in career if seasons[sid]["playoff"] == "0"), key=int)
    code = {(t["season_id"], t["team_id"]): t["team_code"] for t in rows("pwhl_teams.csv")}
    info = {p["player_id"]: p for p in rows("pwhl_players_info.csv")}

    games = defaultdict(dict)  # pid -> {(sid, gid): (date, team)}
    for g in rows("pwhl_player_game_logs.csv"):
        sid, pid = g.get("season_id", ""), g.get("player_id", "")
        d = parse_date(g.get("date_played", ""))
        team = code.get((sid, g.get("player_team", "")))
        if sid in career and pid and d and team:
            games[pid][(sid, g["game_id"])] = (d, team)

    def ref(pid, **extra):
        p = info.get(pid, {})
        return {"id": pid, "name": p.get("player_name") or pid, **extra}

    stats = {}
    for pid, gs in games.items():
        ordered = sorted(gs.values(), key=lambda t: t[0])
        clubs = []
        for _, team in ordered:
            if not clubs or clubs[-1] != team:
                clubs.append(team)
        dob = parse_date(info.get(pid, {}).get("date_of_birth", ""))
        gaps = [((b[0] - a[0]).days, a[0], b[0]) for a, b in zip(ordered, ordered[1:])]
        stats[pid] = {
            "games": len(ordered), "clubs": clubs, "distinct": len(set(clubs)),
            "first": ordered[0][0], "last": ordered[-1][0], "dob": dob,
            "reg_seasons": {sid for (sid, _) in gs if sid in regular},
            "gap": max(gaps, default=(0, None, None)),
            "by_club": Counter(t for _, t in ordered),
        }

    hoppers = sorted(((s["distinct"], pid) for pid, s in stats.items() if s["distinct"] >= 3),
                     key=lambda t: (-t[0], t[1]))
    boomerangs = []
    for pid, s in stats.items():
        c = s["clubs"]
        for i in range(2, len(c)):
            if c[i] == c[i - 2] and c[i] != c[i - 1]:
                boomerangs.append(ref(pid, club=c[i], via=c[i - 1], path=" → ".join(c)))
                break
    full_seasons = [sid for sid in regular if sid in {"1", "5", "8"}]
    ever_present = [pid for pid, s in stats.items() if all(sid in s["reg_seasons"] for sid in full_seasons)]
    latest = max(s["last"] for s in stats.values())
    # "One-game wonder" only once enough time has passed that the player has plausibly moved on.
    one_game = [pid for pid, s in stats.items() if s["games"] == 1 and (latest - s["last"]).days >= 60]
    layoffs = sorted(((s["gap"][0], pid) for pid, s in stats.items() if s["gap"][0] >= LAYOFF_MIN_DAYS), reverse=True)

    def age_at(pid, when):
        dob = stats[pid]["dob"]
        return round((when - dob).days / 365.25, 1) if dob and when else None

    oldest = sorted(((age_at(pid, s["last"]), pid) for pid, s in stats.items() if s["dob"]), reverse=True)[:5]
    youngest = sorted(((age_at(pid, s["first"]), pid) for pid, s in stats.items() if s["dob"]))[:5]
    # Everyone who has played in the newest regular season, by age at their last game.
    newest = max((sid for s in stats.values() for sid in s["reg_seasons"]), key=int)
    ages = [int(age_at(pid, s["last"])) for pid, s in stats.items() if s["dob"] and newest in s["reg_seasons"]]
    most_games = sorted(((s["games"], pid) for pid, s in stats.items()), reverse=True)[:5]
    one_club = sorted(((s["games"], pid) for pid, s in stats.items() if s["distinct"] == 1 and len(s["reg_seasons"]) >= 3),
                      reverse=True)[:5]

    out = {
        "scope": "Regular-season and playoff games since the 2024 inaugural season; preseason excluded.",
        "players": len(stats),
        "club_hoppers": [ref(pid, clubs=n, path=" → ".join(stats[pid]["clubs"]), games=stats[pid]["games"]) for n, pid in hoppers[:8]],
        "club_hoppers_total": len(hoppers),
        "boomerangs": boomerangs[:8],
        "boomerangs_total": len(boomerangs),
        "ever_present": {"seasons": [seasons[s]["season_name"] for s in full_seasons], "count": len(ever_present),
                         "players": [ref(pid, games=stats[pid]["games"]) for pid in sorted(ever_present, key=lambda p: -stats[p]["games"])[:8]]},
        "one_game": {"count": len(one_game), "recent": [ref(pid, date=stats[pid]["first"].isoformat(), club=stats[pid]["clubs"][0])
                     for pid in sorted(one_game, key=lambda p: stats[p]["first"], reverse=True)[:6]]},
        "layoffs": [ref(pid, days=d, from_date=stats[pid]["gap"][1].isoformat(), to_date=stats[pid]["gap"][2].isoformat()) for d, pid in layoffs[:6]],
        "oldest": [ref(pid, age=a, club=stats[pid]["clubs"][-1]) for a, pid in oldest],
        "youngest": [ref(pid, age=a, club=stats[pid]["clubs"][0]) for a, pid in youngest],
        "ages": {"season": seasons[newest]["season_name"].replace(" Regular Season", ""),
                 "median": statistics.median_low(ages), "count": dict(sorted(Counter(ages).items()))},
        "most_games": [ref(pid, games=g, clubs=" → ".join(stats[pid]["clubs"])) for g, pid in most_games],
        "one_club_ironwomen": [ref(pid, games=g, club=stats[pid]["clubs"][0]) for g, pid in one_club],
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.name}: {len(stats)} players; hoppers {len(hoppers)}, boomerangs {len(boomerangs)}, "
          f"ever-present {len(ever_present)}, one-game {len(one_game)}, layoffs {len(layoffs)}")


if __name__ == "__main__":
    main()
