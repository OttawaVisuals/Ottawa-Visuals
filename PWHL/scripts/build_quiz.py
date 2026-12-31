"""Write the daily quiz: five questions a day, the same for everyone.

Run from the repo root, after build_game_pages.py:
  python PWHL/scripts/build_quiz.py

Output: PWHL/data/json/pwhl_quiz.json, holding a few days either side of today.

A day's questions must not change once someone may have seen them, and it is
already tomorrow in some time zones, so everything up to tomorrow is kept as it
is. Later days are rebuilt on every run, which lets data fixes reach them.
Questions only use finished games, finished seasons and player profiles, so the
answers stay right while the current season goes on.
"""

import csv
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pwhl_stats import deduplicate_season_stats, is_goalie, number, skater_totals  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
PAST, AHEAD = 2, 10    # days kept behind and written ahead (an update can fail)
NO_REPEAT = 45         # days before a subject may come back
BIG_GAP = 12           # shots; "outshot" questions need at least this
RECENT = 45            # days that count as a recent game
STATS = [("goals", "goals", 5), ("pim", "penalty minutes", 8), ("hits", "hits", 15),
         ("blocks", "blocked shots", 10), ("shots", "shots on goal", 25), ("assists", "assists", 5)]


def rows(name, data):
    with (data / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def blank(v):
    return v in (None, "", "NA")


def nice(iso, year=True):
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}" + (f", {d.year}" if year else "")


def count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def listed(names):
    names = sorted(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def group(position):
    return "G" if position == "G" else "D" if position in ("D", "LD", "RD") else "F"


class Facts:
    """Everything the questions draw on, worked out once."""

    def __init__(self, data, today):
        self.today = today
        info = rows("pwhl_players_info.csv", data)
        self.info = {p["player_id"]: p for p in info}
        seasons = {s["season_id"]: s for s in rows("pwhl_seasons.csv", data)}
        # The feed has spelled some cities two ways; the newest spelling wins.
        teams = sorted(rows("pwhl_teams.csv", data), key=lambda t: seasons[t["season_id"]]["start_date"]
                       if t["season_id"] in seasons else "")
        self.city = {t["team_id"]: t["team_city"] for t in teams}
        self.label = {sid: s["season_name"].replace(" Regular Season", "") for sid, s in seasons.items()}
        # career is 0 for preseason, whose name the feed spells two ways.
        self.finished = {sid for sid, s in seasons.items()
                         if s["end_date"] < today.isoformat() and s["career"] == "1"}
        self.regular = sorted((sid for sid in self.finished if seasons[sid]["playoff"] == "0"),
                              key=lambda sid: seasons[sid]["start_date"])
        self.last = self.regular[-1]

        self.stats, self.goalies = defaultdict(dict), defaultdict(dict)
        parts = defaultdict(list)
        for r in deduplicate_season_stats(rows("pwhl_player_season_stats.csv", data)):
            if r["season_id"] in self.regular:
                parts[r["season_id"], r["player_id"], is_goalie(r)].append(r)
        for (sid, pid, goalie), rs in parts.items():
            if pid in self.info:
                (self.goalies if goalie else self.stats)[sid][pid] = skater_totals(rs)
        # Players a casual fan has a chance of knowing.
        career = Counter()
        for players in self.stats.values():
            for pid, s in players.items():
                career[pid] += s["points"]
        self.known = {pid for pid, n in career.most_common(90)}

        # clubs: finished regular seasons and playoffs. now: everything else, so a
        # club she just joined or only wore in preseason is never "wrong".
        self.clubs, self.now, self.club_of = defaultdict(set), defaultdict(set), defaultdict(Counter)
        self.names = defaultdict(set)
        for g in rows("pwhl_player_game_logs.csv", data):
            city, pid = self.city.get(g["player_team"]), g["player_id"]
            if not city or pid not in self.info:
                continue
            (self.clubs if g["season_id"] in self.finished else self.now)[pid].add(city)
            if g["season_id"] in self.regular:
                self.club_of[g["season_id"], pid][city] += 1
                self.names[g["season_id"], city, self.info[pid]["first_name"]].add(pid)

        self.games = []
        for g in rows("pwhl_season_game_ids.csv", data):
            path = data / "json" / "games" / f"{g['game_id']}.json"
            if path.exists():
                page = json.loads(path.read_text(encoding="utf-8"))
                if not page["preseason"]:
                    self.games.append(page)
        gaps = [g for g in self.games if abs(g["sog"][0] - g["sog"][1]) >= BIG_GAP]
        self.gap_games = gaps
        self.gap_wins = sum((g["sog"][0] > g["sog"][1]) == (g["final"][0] > g["final"][1]) for g in gaps)

    def name(self, pid):
        return f"{self.info[pid]['first_name']} {self.info[pid]['last_name']}"


def choices(rng, right, wrong):
    options = [right, *wrong]
    rng.shuffle(options)
    return {"options": options, "answer": options.index(right)}


def player_link(f, pid):
    return {"href": f"player.html?id={pid}", "text": f"See {f.name(pid)}'s page"}


def game_link(g):
    return {"href": f"game.html?id={g['id']}", "text": "See the game"}


def real_or_fake(true, claim, why, link, key):
    return {"kicker": "Real or fake?", "text": claim, "options": ["Real", "Fake"],
            "answer": 0 if true else 1, "why": why, "link": link, "key": key}


# ---- The five questions -----------------------------------------------------

def finish_the_game(f, rng, day):
    since = (f.today - timedelta(days=RECENT)).isoformat()
    recent = [g for g in f.gap_games if g["date"] >= since]
    g = rng.choice(recent if recent and rng.random() < 0.6 else f.gap_games)
    more = 0 if g["sog"][0] > g["sog"][1] else 1
    winner = 0 if g["final"][0] > g["final"][1] else 1
    city = [t["city"] for t in g["teams"]]
    how = {"SO": " in a shootout", "OT": " in overtime"}.get(g["extra"], "")
    return {"kicker": "Finish the game",
            "text": f"{city[more]} outshot {city[1 - more]} {g['sog'][more]} to {g['sog'][1 - more]} on {nice(g['date'])}. Who won?",
            "options": city, "answer": winner,
            "why": f"{city[winner]} won {g['final'][winner]}–{g['final'][1 - winner]}{how}. Teams that outshoot the other side by "
                   f"{BIG_GAP} or more have won only {f.gap_wins} of {len(f.gap_games)} games.",
            "link": game_link(g), "key": f"game:{g['id']}"}


def same_birthday(f, rng, true):
    people = sorted((pid for pid, p in f.info.items() if not blank(p["date_of_birth"]) and f.clubs[pid]), key=int)
    dob = {pid: f.info[pid]["date_of_birth"] for pid in people}
    if true:
        shared = defaultdict(list)
        for pid in people:
            shared[dob[pid]].append(pid)
        a, b = rng.sample(rng.choice([v for v in shared.values() if len(v) > 1]), 2)
    else:
        a = rng.choice([p for p in people if p in f.known])
        b = rng.choice([p for p in people if p in f.known and dob[p][:4] == dob[a][:4] and dob[p][5:7] != dob[a][5:7]])
    why = (f"Both were born on {nice(dob[a])}." if true
           else f"{f.name(a)} was born on {nice(dob[a])}, and {f.name(b)} on {nice(dob[b])}.")
    return real_or_fake(true, f"{f.name(a)} and {f.name(b)} were born on exactly the same day.", why,
                        {"href": "origins.html", "text": "See more birthday twins"}, f"birthday:{min(a, b, key=int)}")


def name_count(f, rng, true):
    pool = sorted((k, len(v)) for k, v in f.names.items() if (len(v) >= 3 if true else len(v) == 2))
    (sid, city, name), n = rng.choice(pool)
    claim = n if true else 3  # the usual real answer, so the number gives nothing away
    who = ", ".join(sorted(f.name(p) for p in f.names[sid, city, name]))
    return real_or_fake(true, f"{city} had {claim} players named {name} in {f.label[sid]}.",
                        f"{'Yes' if true else f'It was only {n}'}: {who}.",
                        {"href": "teams.html", "text": "See more team oddities"}, f"name:{sid}:{city}:{name}")


def big_crowd(f, rng, true):
    pool = [g for g in f.games if g["crowd"] and (g["crowd"] >= 10000 if true else 2000 <= g["crowd"] <= 6000)]
    g = rng.choice(pool)
    away, home = (t["city"] for t in g["teams"])
    claim = (g["crowd"] if true else g["crowd"] * rng.uniform(2.2, 3)) // 1000 * 1000
    return real_or_fake(true, f"More than {int(claim):,} people watched {away} play {home} on {nice(g['date'])}.",
                        f"The reported crowd was {g['crowd']:,}.", game_link(g), f"crowd:{g['id']}")


def fast_start(f, rng, true):
    pool = []
    for g in f.games:
        for side in (0, 1):
            first = min((x["t"] for x in g["goals"] if x["side"] == side), default=None)
            if first is not None and (0 < first < 60 if true else first >= 900):
                pool.append((g, side, first))
    g, side, first = rng.choice(pool)
    us, them = g["teams"][side]["city"], g["teams"][1 - side]["city"]
    when = " ".join(count(n, word) for n, word in ((first // 60, "minute"), (first % 60, "second")) if n)
    return real_or_fake(true, f"{us} scored in the first minute against {them} on {nice(g['date'])}.",
                        f"{us}'s first goal came {when} in.",
                        game_link(g), f"fast:{g['id']}:{side}")


def true_or_false(f, rng, day):
    maker = [same_birthday, big_crowd, name_count, fast_start][day % 4]
    return maker(f, rng, rng.random() < 0.5)


def higher_or_lower(f, rng, day):
    sid = rng.choice(f.regular[-2:])
    stat, words, gap = rng.choice(STATS)
    players = sorted((pid for pid in f.stats[sid] if pid in f.known), key=int)
    a = rng.choice(players)
    value = lambda pid: f.stats[sid][pid][stat]  # noqa: E731
    close = [p for p in players if gap <= abs(value(p) - value(a)) <= gap * 4]
    if not close:
        return None
    b = rng.choice(close)
    top, low = (a, b) if value(a) > value(b) else (b, a)
    return {"kicker": "Higher or lower", "text": f"Who had more {words} in the {f.label[sid]} regular season?",
            **choices(rng, f.name(top), [f.name(low)]),
            "why": f"{f.name(top)} had {value(top)}. {f.name(low)} had {value(low)}.",
            "link": player_link(f, top), "key": f"more:{sid}:{stat}:{min(a, b, key=int)}:{max(a, b, key=int)}"}


def odd_one_out(f, rng, day):
    known = sorted(f.known, key=int)
    if day % 2:
        city = rng.choice(sorted({c for p in known for c in f.clubs[p]}))
        yes = [p for p in known if city in f.clubs[p]]
        no = [p for p in known if city not in f.clubs[p] | f.now[p] and f.clubs[p]]
        if len(yes) < 3 or not no:
            return None
        three, odd = rng.sample(yes, 3), rng.choice(no)
        text = f"Three of these players played for {city} by the end of {f.label[f.last]}. Who didn't?"
        why = f"By then, {f.name(odd)} had only played for {listed(f.clubs[odd])}."
        key = f"club:{city}:{odd}"
    else:
        region = lambda p: f.info[p]["hometown"].rpartition(", ")[2]  # noqa: E731
        places = {"ON": "Ontario", "QC": "Quebec", "MN": "Minnesota", "MA": "Massachusetts", "NY": "New York State",
                  "AB": "Alberta", "BC": "British Columbia", "MI": "Michigan", "WI": "Wisconsin", "SK": "Saskatchewan"}
        code = rng.choice([c for c in places if sum(region(p) == c for p in known) >= 3])
        three = rng.sample([p for p in known if region(p) == code], 3)
        odd = rng.choice([p for p in known if region(p) != code and not blank(f.info[p]["hometown"])])
        text = f"Three of these players are from {places[code]}. Who isn't?"
        why = f"{f.name(odd)} is from {f.info[odd]['hometown']}."
        key = f"from:{code}:{odd}"
    return {"kicker": "Odd one out", "text": text, **choices(rng, f.name(odd), [f.name(p) for p in three]),
            "why": why, "link": player_link(f, odd), "key": key}


def who_is_she(f, rng, day):
    """Three clues; each extra one costs a point."""
    sid = f.last
    regulars = {p for p, s in f.goalies[sid].items() if s["gp"] >= 12}
    pool = sorted((p for p in (set(f.stats[sid]) & f.known) | regulars
                   if not blank(f.info[p]["hometown"]) and not blank(f.info[p]["date_of_birth"])), key=int)
    pid = rng.choice(pool)
    p, kind = f.info[pid], group(f.info[pid]["position"])
    others = [x for x in pool if group(f.info[x]["position"]) == kind and f.info[x]["hometown"] != p["hometown"]
              and not set(f.club_of[sid, x]) & set(f.club_of[sid, pid])]
    if len(others) < 3:
        return None
    club = listed(f.club_of[sid, pid])
    if kind == "G":
        line = f"In the {f.label[sid]} regular season she played {f.goalies[sid][pid]['gp']} games in net for {club}."
    else:
        s = f.stats[sid][pid]
        line = f"In the {f.label[sid]} regular season she had {count(s['goals'], 'goal')} and {count(s['assists'], 'assist')} for {club}."
    word = {"G": "goalie", "D": "defender", "F": "forward"}[kind]
    return {"kicker": "Who is she?", "text": "Three clues. Each extra clue costs a point.",
            "clues": [f"She's a {word}, born in {p['date_of_birth'][:4]}.", f"Her hometown is {p['hometown']}.", line],
            **choices(rng, f.name(pid), [f.name(x) for x in rng.sample(others, 3)]),
            "why": f"It's {f.name(pid)}, from {p['hometown']}.",
            "photo": "" if blank(p["primary_image"]) else p["primary_image"],
            "link": player_link(f, pid), "key": f"who:{pid}"}


SLOTS = [finish_the_game, true_or_false, higher_or_lower, odd_one_out, who_is_she]


def make_day(f, day, used):
    """Same day, same data, same past: same questions."""
    quiz = []
    for slot, maker in enumerate(SLOTS):
        rng = random.Random(f"{day}:{slot}")
        spare = None
        for _ in range(300):
            q = maker(f, rng, date.fromisoformat(day).toordinal())
            if q is None:
                continue
            spare = spare or q
            if q["key"] not in used:
                break
        else:
            q = spare
        quiz.append(q)
    return quiz


def build(data, today, old):
    f = Facts(data, today)
    days = {d: q for d, q in old.get("days", {}).items()
            if (today - timedelta(days=PAST)).isoformat() <= d <= (today + timedelta(days=1)).isoformat()}
    past = {d: keys for d, keys in old.get("used", {}).items()
            if d >= (today - timedelta(days=NO_REPEAT)).isoformat() and d <= (today + timedelta(days=1)).isoformat()}
    for ahead in range(AHEAD + 1):
        day = (today + timedelta(days=ahead)).isoformat()
        if day not in days:
            days[day] = make_day(f, day, {k for keys in past.values() for k in keys})
        past[day] = [q["key"] for q in days[day]]
    return {"days": dict(sorted(days.items())), "used": dict(sorted(past.items()))}


def main(data=DATA, today=None):
    today = today or datetime.now(timezone.utc).date()
    path = data / "json" / "pwhl_quiz.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    quiz = build(data, today, old)
    path.write_text(json.dumps(quiz, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  quiz ready to {max(quiz['days'])}, {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
