"""Build one small JSON per finished game for game.html?id=<game id>.

Run from the repo root, after build_dashboard_json.py (it reuses that script's
player photos):
  python PWHL/scripts/build_game_pages.py

Output: PWHL/data/json/games/<game id>.json and pwhl_game_teasers.json (the
newest games' oddest stat and award, for the home page).

Each game carries its shots for the replay, its oddest stats and one unofficial
player award. "Odd" is measured, not picked by hand: every stat below is worked
out for every game, and the one that fewest regular-season and playoff games
matched or beat wins. Preseason games get a page but don't count as a benchmark.
Games whose goals don't add up to the official score are skipped.
"""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pwhl_stats import number, unique_shots  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
OUT = DATA / "json" / "games"
TEASERS = 12          # newest games listed for the home page
ALSO_ODD_SHARE = 0.2  # a runner-up must be at least this rare
REGULATION = 3600
NTH = {1: "first", 2: "second", 3: "third"}


def rows(name):
    with (DATA / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def blank(v):
    return v in (None, "", "NA")


def true(v):
    return str(v).upper() in ("TRUE", "1", "1.0")


def clock(seconds):
    seconds = int(round(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def spell(seconds):
    """91 -> '1 minute 31 seconds'."""
    m, s = divmod(int(round(seconds)), 60)
    parts = [f"{n} {word}{'' if n == 1 else 's'}" for n, word in ((m, "minute"), (s, "second")) if n]
    return " ".join(parts) or "0 seconds"


def count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def period_of(t):
    """Period a moment belongs to; 20:00 of the first is still the first."""
    return max(1, -(-int(t) // 1200))


def period_name(p):
    return f"{NTH[p]} period" if p in NTH else "overtime"


# ------------------------------------------------------------------ one game

def place_shots(shots, home_id):
    """[[second, side, x, y, goal, shooter, goalie]], home attacking right.

    The feed normally draws the home side shooting left; the middle shot of each
    side and period shows which way it was, so a flipped period is turned back.
    """
    xs = defaultdict(list)
    for s in shots:
        if not blank(s["x_coord"]) and not blank(s["y_coord"]):
            xs[(s["period_of_game"], s["team_id"])].append(float(s["x_coord"]))
    turn = {key: 1 if sorted(v)[len(v) // 2] > 0 else -1 for key, v in xs.items()}
    placed = []
    for s in shots:
        side = 1 if s["team_id"] == home_id else 0
        x = y = None
        if not blank(s["x_coord"]) and not blank(s["y_coord"]):
            # Turning the rink half way round flips both directions.
            d = turn[(s["period_of_game"], s["team_id"])] * (1 if side else -1)
            x, y = round(float(s["x_coord"]) * d, 1), round(float(s["y_coord"]) * d, 1)
            if abs(x) > 100 or abs(y) > 42.5:
                x = y = None
        placed.append([int(float(s["sec_from_start"])), side, x, y, int(true(s.get("goal"))),
                       s["player_id"], "" if blank(s.get("goalie_id")) else s["goalie_id"]])
    return sorted(placed, key=lambda s: s[0])


def read_goals(events, home_id):
    goals, score = [], [0, 0]
    for e in sorted((e for e in events if e["event"] == "goal"), key=lambda e: float(e["sec_from_start"])):
        side = 1 if e["team_id"] == home_id else 0
        score[side] += 1
        goals.append({
            "t": int(float(e["sec_from_start"])), "side": side, "pid": e["player_id"],
            "a": [e[k] for k in ("player_two_id", "player_three_id") if not blank(e.get(k))],
            "tags": [tag for tag, field in (("PP", "power_play"), ("SH", "short_handed"),
                                            ("EN", "empty_net"), ("PS", "penalty_shot")) if true(e.get(field))],
            "score": list(score),
        })
    return goals


def assemble(summary, meta, events, shots, logs, teams):
    """Everything known about one game, or None if the goals don't match the score."""
    home_id = meta["home_team_id"]
    sides = [teams.get((meta["season_id"], meta["visiting_team_id"])), teams.get((meta["season_id"], home_id))]
    if not events or None in sides:
        return None
    final = [int(summary["visitor_score"]), int(summary["home_score"])]
    goals = read_goals(events, home_id)
    shootout = [[1 if e["team_id"] == home_id else 0, e["player_id"], int(true(e["goal"])),
                 "" if blank(e.get("goalie_id")) else e["goalie_id"]]
                for e in events if e["event"] == "shootout"]
    played = list(goals[-1]["score"]) if goals else [0, 0]
    if shootout:
        played[0 if final[0] > final[1] else 1] += 1
    if played != final or final[0] == final[1]:
        return None

    lines = []
    for r in logs:
        line = {"pid": r["player_id"], "side": 1 if r["player_team"] == home_id else 0,
                "goalie": r["goalie"] == "1"}
        if line["goalie"]:
            line.update(sa=int(number(r["shots_against"])), sv=int(number(r["saves"])),
                        ga=int(number(r["goals_against"])), toi=int(number(r["seconds_played"])))
        else:
            line.update({k: int(number(r[f])) for k, f in (
                ("g", "goals"), ("a", "assists"), ("p", "points"), ("pm", "plusminus"), ("sog", "shots"),
                ("pim", "penalty_minutes"), ("hits", "hits"), ("blk", "shots_blocked_by_player"),
                ("fow", "faceoffs_won"), ("fot", "faceoffs_taken"), ("toi", "ice_time_seconds"))})
        lines.append(line)

    team = {key: [sum(l[key] for l in lines if not l["goalie"] and l["side"] == s) for s in (0, 1)]
            for key in ("hits", "blk", "fow")}
    team["pim"] = [int(sum(number(e["penalty_length"]) for e in events if e["event"] == "penalty"
                           and (e["team_id"] == home_id) == bool(s))) for s in (0, 1)]
    placed = place_shots(shots, home_id)
    extra = next((k for k, on in (("SO", shootout), ("OT", goals and goals[-1]["t"] > REGULATION)) if on), None)
    end = goals[-1]["t"] if extra == "OT" else REGULATION + 300 if extra == "SO" else REGULATION
    # Three preseason games added a practice overtime after a decided game: not
    # part of the result. In a real overtime a later shot is a clock slip.
    placed = [[min(s[0], end), *s[1:]] for s in placed if extra or s[0] <= end]
    return {
        "id": summary["game_id"], "season": meta["season_id"], "date": meta["date_played"],
        "teams": sides, "final": final, "won": 0 if final[0] > final[1] else 1, "extra": extra, "end": end,
        "venue": summary["venue"], "crowd": int(number(summary["attendance"])),
        "wall": int(number(summary["game_length_seconds"])),
        "goals": goals, "shots": placed, "shootout": shootout, "lines": lines, "team": team,
        "sog": [sum(s[1] == side for s in placed) for side in (0, 1)],
    }


# -------------------------------------------------------------- odd stats
# Each entry: key: (value, sentence). A bigger value is always the odder one;
# a key that is missing means "nothing of the kind happened". Stats sharing a
# FAMILY tell the same story, so a page never shows two of them.

ODD = {  # key: (family, title, icon)
    "outshot_win": ("shots", "Outshot, won anyway", "sniper"),
    "shots_high": ("shots", "Goalies had no night off", "trigger"),
    "shots_low": ("shots", "Did anyone bring a puck?", "hardluck"),
    "team_shots_low": ("shots", "Shooting was optional", "hardluck"),
    "goals_high": ("goals", "Goals, goals, goals", "point-producer"),
    "goals_none": ("goals", "Sixty minutes of nearly nothing", "fairplay"),
    "margin": ("goals", "Not a close one", "impact-high"),
    "period_goals": ("goals", "One busy period", "point-producer"),
    "opener": ("opener", "Don't be late to your seat", "icebreaker"),
    "late_first": ("opener", "The long wait", "ironwoman"),
    "pair": ("burst", "Blink and you missed one", "trigger"),
    "three": ("burst", "Three in a hurry", "trigger"),
    "comeback": ("comeback", "The comeback", "balance"),
    "late_tie": ("late", "Saved at the bell", "closer"),
    "late_win": ("late", "Won at the bell", "closer"),
    "swings": ("comeback", "Nobody could hold a lead", "balance"),
    "quiet": ("quiet", "Radio silence", "impact-low"),
    "period_shots": ("quiet", "A very quiet period", "impact-low"),
    "pim_high": ("pim", "A full penalty box", "goon"),
    "pim_none": ("pim", "Perfect manners", "fairplay"),
    "hits": ("hits", "A bruising night", "hammer"),
    "blocks": ("blocks", "Bodies in the way", "shield"),
    "faceoffs": ("faceoffs", "One-way faceoffs", "faceoff"),
    "saves": ("saves", "Somebody buy that goalie dinner", "shield"),
    "empty_net": ("empty", "Nobody home", "vulture"),
    "power_play": ("special", "Power plays that worked", "value"),
    "short_handed": ("special", "Short a skater, still scored", "pk"),
    "long_ot": ("long", "Hope you brought snacks", "workhorse"),
    "shootout": ("long", "The endless shootout", "closer"),
    "one_scorer": ("scorers", "A one-player offence", "lonewolf"),
    "many_scorers": ("scorers", "Everybody gets one", "diversity"),
    "crowd": ("crowd", "A very big crowd", "topline"),
    "quick_night": ("wall", "Home before bedtime", "ironwoman"),
    "slow_night": ("wall", "Past everyone's bedtime", "workhorse"),
}
# Zero hits or blocks across a whole game means the feed didn't count them.
NEEDS_TRACKING = {"hits": "hits", "blocks": "blk", "faceoffs": "fow",
                  "hammer": "hits", "shield": "blk", "faceoff": "fow"}


def odd_stats(g, name):
    away, home = (t["city"] for t in g["teams"])
    city, won, lost = (away, home), g["won"], 1 - g["won"]
    goals, out = g["goals"], {}
    result = f"{g['final'][won]}–{g['final'][lost]}"
    reg = [s for s in g["shots"] if s[0] <= REGULATION]
    sog = [sum(s[1] == side for s in reg) for side in (0, 1)]

    gap = g["sog"][lost] - g["sog"][won]
    if gap >= 5:
        out["outshot_win"] = gap, f"{city[lost]} had {g['sog'][lost]} shots on goal to {city[won]}'s {g['sog'][won]}, and {city[won]} won {result}."
    out["shots_high"] = sum(sog), f"The teams combined for {sum(sog)} shots on goal in 60 minutes."
    out["shots_low"] = -sum(sog), f"The teams managed only {sum(sog)} shots on goal between them in 60 minutes."
    few = 0 if sog[0] < sog[1] else 1
    out["team_shots_low"] = -sog[few], f"{city[few]} put only {count(sog[few], 'shot')} on goal in 60 minutes."

    in_reg = sum(x["t"] <= REGULATION for x in goals)
    if len(goals) >= 6:
        out["goals_high"] = len(goals), f"{len(goals)} goals went in, not counting any shootout."
    if in_reg <= 1:
        out["goals_none"] = -in_reg, ("Nobody scored in 60 minutes." if not in_reg
                                      else "One goal was all 60 minutes produced.")
    if g["final"][won] - g["final"][lost] >= 4:
        out["margin"] = g["final"][won] - g["final"][lost], f"{city[won]} won by {g['final'][won] - g['final'][lost]}."
    busiest = Counter(period_of(x["t"]) for x in goals).most_common(1)
    if busiest and busiest[0][1] >= 4:
        out["period_goals"] = busiest[0][1], f"{busiest[0][1]} goals went in during the {period_name(busiest[0][0])} alone."

    if goals:
        first = goals[0]
        if first["t"] <= 120:
            out["opener"] = -first["t"], f"{name(first['pid'])} scored {spell(first['t'])} after the opening faceoff."
        if first["t"] >= 2400:
            out["late_first"] = first["t"], f"The first goal took {spell(first['t'])} of hockey to arrive."
    for key, n, limit in (("pair", 2, 30), ("three", 3, 180)):
        runs = [(goals[i + n - 1]["t"] - goals[i]["t"], i) for i in range(len(goals) - n + 1)]
        if runs and min(runs)[0] <= limit:
            took, i = min(runs)
            burst = goals[i:i + n]
            who = ", then ".join(f"{name(x['pid'])} for {city[x['side']]}" for x in burst)
            out[key] = -took, (
                f"{name(burst[0]['pid'])} scored {'twice' if n == 2 else 'three times'} in {spell(took)}."
                if len({x["pid"] for x in burst}) == 1
                else f"{'Two' if n == 2 else 'Three'} goals in {spell(took)}: {who}.")

    worst, swings, leader, before = 0, 0, None, [0, 0]
    tie_goal = win_goal = None
    for x in goals:
        s = x["score"]
        worst = max(worst, s[lost] - s[won])
        lead = None if s[0] == s[1] else 0 if s[0] > s[1] else 1
        if lead is None:
            tie_goal = x
        elif before[0] == before[1]:
            win_goal = x
        if lead is not None and leader is not None and lead != leader:
            swings += 1
        leader, before = lead if lead is not None else leader, s
    if worst >= 2:
        out["comeback"] = worst, f"{city[won]} trailed by {worst} and still won {result}."
    if swings >= 2:
        out["swings"] = swings, f"The lead switched teams {'twice' if swings == 2 else f'{swings} times'}."
    if tie_goal and REGULATION - 120 <= tie_goal["t"] <= REGULATION:
        out["late_tie"] = tie_goal["t"], f"{name(tie_goal['pid'])} tied it for {city[tie_goal['side']]} with {clock(REGULATION - tie_goal['t'])} left in the third period."
    if win_goal and not g["extra"] and win_goal["t"] >= REGULATION - 180:
        out["late_win"] = win_goal["t"], f"{name(win_goal['pid'])} won it for {city[win_goal['side']]} with {clock(REGULATION - win_goal['t'])} left."

    spells = []
    for side in (0, 1):
        times = [0] + [s[0] for s in reg if s[1] == side] + [REGULATION]
        spells += [(b - a, side) for a, b in zip(times, times[1:])]
        for p in (1, 2, 3):
            n = sum(s[1] == side and period_of(s[0]) == p for s in reg)
            if n <= 3 and n < -out.get("period_shots", (-9,))[0]:
                out["period_shots"] = -n, f"{city[side]} had {count(n, 'shot') if n else 'no shots'} on goal in the whole {period_name(p)}."
    longest, side = max(spells)
    out["quiet"] = longest, f"{city[side]} went {spell(longest)} without a shot on goal."

    pim = sum(g["team"]["pim"])
    if pim >= 16:
        out["pim_high"] = pim, f"The teams piled up {pim} penalty minutes."
    if pim <= 4:
        out["pim_none"] = -pim, "Not a single penalty was called." if not pim else f"The teams took {pim} penalty minutes between them."
    out["hits"] = sum(g["team"]["hits"]), f"The teams threw {sum(g['team']['hits'])} hits."
    most = 0 if g["team"]["blk"][0] > g["team"]["blk"][1] else 1
    out["blocks"] = g["team"]["blk"][most], f"{city[most]} players blocked {g['team']['blk'][most]} shots."
    draws = sum(g["team"]["fow"])
    if draws:
        best = 0 if g["team"]["fow"][0] > g["team"]["fow"][1] else 1
        out["faceoffs"] = g["team"]["fow"][best] / draws, f"{city[best]} won {g['team']['fow'][best]} of {draws} faceoffs."
    goalie = max((l for l in g["lines"] if l["goalie"]), key=lambda l: l["sv"], default=None)
    if goalie and goalie["sv"] >= 30:
        out["saves"] = goalie["sv"], f"{name(goalie['pid'])} made {goalie['sv']} saves for {city[goalie['side']]}."

    for key, tag, text, least in (("empty_net", "EN", "empty-net", 2), ("power_play", "PP", "power-play", 3),
                                  ("short_handed", "SH", "short-handed", 1)):
        tagged = [x for x in goals if tag in x["tags"]]
        if len(tagged) >= least:
            out[key] = len(tagged), (
                f"{name(tagged[0]['pid'])} scored with {city[tagged[0]['side']]} short a skater." if key == "short_handed" and len(tagged) == 1
                else f"The game had {count(len(tagged), text + ' goal')}.")
    if g["extra"] == "OT" and g["end"] > REGULATION + 300:
        out["long_ot"] = g["end"], f"It took {spell(g['end'])} of hockey to find a winner."
    if len(g["shootout"]) > 6:
        out["shootout"] = len(g["shootout"]), f"The shootout needed {len(g['shootout'])} shooters."

    for side in (0, 1):
        mine = [x["pid"] for x in goals if x["side"] == side]
        if len(mine) >= 2 and len(set(mine)) == 1 and len(mine) > out.get("one_scorer", (0,))[0]:
            out["one_scorer"] = len(mine), f"{name(mine[0])} scored {'both' if len(mine) == 2 else f'all {len(mine)}'} of {city[side]}'s goals."
    scorers = {x["pid"] for x in goals}
    if len(goals) >= 5 and len(scorers) == len(goals):
        out["many_scorers"] = len(goals), f"{len(goals)} goals, {len(goals)} different scorers."
    if g["crowd"] >= 10000 and not g["preseason"]:
        out["crowd"] = g["crowd"], f"{g['crowd']:,} people were in the building."
    if not g["extra"] and g["wall"]:
        real = f"{count(g['wall'] // 3600, 'hour')} {count(g['wall'] % 3600 // 60, 'minute')}"
        if g["wall"] < 8100:
            out["quick_night"] = -g["wall"], f"The whole thing was over in {real}."
        else:
            out["slow_night"] = g["wall"], f"It took {real} to play 60 minutes."
    return out


# ------------------------------------------------------ unofficial awards

AWARDS = {  # key: (family, title, icon, joke)
    "goon": ("pim", "The Goon", "goon", "The penalty box should have a name plate."),
    "hammer": ("hits", "The Hammer", "hammer", "Finished every check, and started a few."),
    "shield": ("blocks", "The Human Shield", "shield", "Ice packs are on the league."),
    "trigger": ("shots", "Trigger Finger", "trigger", "Shoot first, ask later."),
    "hardluck": ("shots", "Hard Luck", "hardluck", "The puck simply refused."),
    "sniper": ("scorers", "The Sniper", "sniper", "Ruthless efficiency."),
    "producer": ("scorers", "The Point Producer", "point-producer", "On the scoresheet, repeatedly."),
    "playmaker": ("assists", "The Playmaker", "playmaker", "Would rather set it up than shoot it."),
    "lonewolf": ("wolf", "The Lone Wolf", "lonewolf", "No assist, no witnesses."),
    "menace": ("special", "Shorthanded Menace", "pk", "Scored while a skater down."),
    "vulture": ("empty", "The Vulture", "vulture", "The other goalie was on the bench."),
    "buzzer": ("late", "Buzzer Beater", "closer", "Somebody was watching the clock."),
    "earlybird": ("opener", "The Early Bird", "trigger", "Some people were still in line for popcorn."),
    "overtime": ("long", "Overtime Hero", "icebreaker", "Sent everyone home."),
    "bomber": ("bomber", "The Blue-Line Bomber", "hammer", "Not technically a defender's job."),
    "workhorse": ("long", "The Workhorse", "workhorse", "Sitting down is for other people."),
    "faceoff": ("faceoffs", "The Draw Master", "faceoff", "Owned the dot."),
    "plus": ("goals", "Right Place, Right Time", "impact-high", "Good things kept happening nearby."),
    "wall": ("saves", "The Brick Wall", "shield", "Nothing to see here, and nothing went in."),
    "robbed": ("saves", "Deserved Better", "hardluck", "Did everything except win."),
}


def award_lines(g):
    """{award: [(value, player, side, what they did)]}, every player who qualifies."""
    out = defaultdict(list)
    for l in g["lines"]:
        pid, side = l["pid"], l["side"]
        add = lambda key, value, text: out[key].append((value, pid, side, text))
        if l["goalie"]:
            if side == g["won"] and l["ga"] == 0 and l["toi"] >= 3000:
                add("wall", l["sv"], f"stopped all {l['sv']} shots")
            if side != g["won"] and l["sv"] >= 30:
                add("robbed", l["sv"], f"made {l['sv']} saves and lost")
            continue
        if l["pim"] >= 4:
            add("goon", l["pim"], f"{l['pim']} penalty minutes")
        if l["hits"] >= 4:
            add("hammer", l["hits"], f"{l['hits']} hits")
        if l["blk"] >= 3:
            add("shield", l["blk"], f"{l['blk']} blocked shots")
        if l["sog"] >= 3:
            add("trigger", l["sog"], f"{l['sog']} shots on goal")
        if l["sog"] >= 5 and not l["g"]:
            add("hardluck", l["sog"], f"{l['sog']} shots on goal, no goals")
        if l["g"] >= 2:
            add("sniper", l["g"] * 100 - l["sog"], f"{l['g']} goals on {count(l['sog'], 'shot')}")
            if l["defence"]:
                add("bomber", l["g"], f"{l['g']} goals from the blue line")
        if l["p"] >= 3:
            add("producer", l["p"], f"{l['p']} points: {count(l['g'], 'goal')}, {count(l['a'], 'assist')}")
        if l["a"] >= 2:
            add("playmaker", l["a"], f"{l['a']} assists")
        if l["pm"] >= 3:
            add("plus", l["pm"], f"on the ice for a +{l['pm']} night")
        if l["toi"] >= 1620:
            add("workhorse", l["toi"], f"{clock(l['toi'])} of ice time")
        if l["fot"] >= 10 and l["fow"] / l["fot"] >= 0.6:
            add("faceoff", l["fow"] / l["fot"], f"won {l['fow']} of {l['fot']} faceoffs")
    for x in g["goals"]:
        into = x["t"] - (period_of(x["t"]) - 1) * 1200
        add = lambda key, value, text: out[key].append((value, x["pid"], x["side"], text))
        if not x["a"] and not {"EN", "PS"} & set(x["tags"]):
            add("lonewolf", 1, "an unassisted goal")
        if "SH" in x["tags"]:
            add("menace", 1, "a short-handed goal")
        if "EN" in x["tags"]:
            add("vulture", 1, "an empty-net goal")
        if into >= 1170 and x["t"] <= REGULATION:
            add("buzzer", into, f"a goal with {count(1200 - into, 'second')} left in the {period_name(period_of(x['t']))}")
        if into <= 60 and x["t"] <= REGULATION:
            add("earlybird", -into, f"a goal {count(into, 'second')} into the {period_name(period_of(x['t']))}")
        if x["t"] > REGULATION:
            add("overtime", 1, f"the winner {spell(x['t'] - REGULATION)} into overtime")
    return out


# ------------------------------------------------------------- rarity

class Rarity:
    """How many benchmark games matched or beat a value."""

    def __init__(self, games, values):
        self.games = [g for g in games if not g["preseason"]]
        self.values = values  # {game id: {key: value}}

    def tracked(self, g, key):
        field = NEEDS_TRACKING.get(key)
        return not field or sum(g["team"][field]) > 0

    def of(self, key, value):
        pool = [g for g in self.games if self.tracked(g, key)]
        reached = sum(self.values[g["id"]].get(key, float("-inf")) >= value for g in pool)
        return reached, len(pool)


def share(entry):
    # A preseason game can beat every benchmark game; count it as one.
    return max(entry["n"], 1) / entry["of"]


def pick(g, odd, awards, odd_rarity, award_rarity, name):
    ranked = []
    for order, key in enumerate(ODD):
        if key in odd and odd_rarity.tracked(g, key):
            family, title, icon = ODD[key]
            n, of = odd_rarity.of(key, odd[key][0])
            ranked.append((order, family, {"key": key, "title": title, "icon": icon, "text": odd[key][1], "n": n, "of": of}))
    ranked.sort(key=lambda r: (share(r[2]), r[0]))
    shown, families = [], set()
    for _, family, entry in ranked:
        if family not in families and (not shown or share(entry) <= ALSO_ODD_SHARE):
            shown.append(entry)
            families.add(family)
        if len(shown) == 3:
            break

    choices = []
    for order, key in enumerate(AWARDS):
        if key not in awards or not award_rarity.tracked(g, key):
            continue
        family, title, icon, joke = AWARDS[key]
        best = max(a[0] for a in awards[key])
        tied = list({a[1]: a for a in awards[key] if a[0] == best}.values())
        n, of = award_rarity.of(key, best)
        _, pid, side, text = tied[0]
        choices.append((ODD[shown[0]["key"]][0] == family, max(n, 1) / of, len(tied), order, {
            "key": key, "title": title, "icon": icon, "joke": joke, "pid": pid, "side": side, "text": text,
            "with": [a[1] for a in tied[1:]], "n": n, "of": of}))
    # An award that repeats the headline stat, or is widely shared, is a last resort.
    choices.sort(key=lambda c: (c[0], c[2] > 2, c[1], c[2], c[3]))
    return shown, choices[0][4] if choices else None


def main():
    if not (DATA / "pwhl_pbp.csv").exists():
        print("  no play-by-play file; keeping the last game pages")
        return
    seasons = {s["season_id"]: s for s in rows("pwhl_seasons.csv")}
    teams = {(t["season_id"], t["team_id"]): {"code": t["team_code"], "city": t["team_city"] or t["team_name"],
                                              "name": t["team_name"]} for t in rows("pwhl_teams.csv")}
    info = {p["player_id"]: p for p in rows("pwhl_players_info.csv")}
    meta = {m["game_id"]: m for m in rows("pwhl_season_game_ids.csv")}
    index = json.loads((DATA / "json" / "pwhl_players_index.json").read_text(encoding="utf-8"))
    photos = {str(p["id"]): p.get("image") for p in index}
    pbp = rows("pwhl_pbp.csv")
    events, shots, logs, named = defaultdict(list), defaultdict(list), defaultdict(list), {}
    for e in pbp:
        events[e["game_id"]].append(e)
        if not blank(e["player_id"]):
            named[e["player_id"]] = f"{e['player_name_first']} {e['player_name_last']}"
    for s in unique_shots(pbp):
        shots[s["game_id"]].append(s)
    for r in rows("pwhl_player_game_logs.csv"):
        logs[r["game_id"]].append(r)

    def name(pid):
        p = info.get(pid)
        return f"{p['first_name']} {p['last_name']}" if p else named.get(pid, f"Player {pid}")

    games, skipped = [], []
    for summary in rows("pwhl_game_summaries.csv"):
        gid = summary["game_id"]
        if not true(summary["is_final"]) or gid not in meta:
            continue
        g = assemble(summary, meta[gid], events[gid], shots[gid], logs[gid], teams)
        if g is None:
            skipped.append(gid)
            continue
        season = seasons[g["season"]]
        g["preseason"] = season["career"] != "1" and season["playoff"] != "1"
        for l in g["lines"]:
            l["defence"] = (info.get(l["pid"]) or {}).get("position", "") in ("D", "LD", "RD")
        games.append(g)

    odd = {g["id"]: odd_stats(g, name) for g in games}
    awards = {g["id"]: award_lines(g) for g in games}
    odd_rarity = Rarity(games, {i: {k: v[0] for k, v in o.items()} for i, o in odd.items()})
    award_rarity = Rarity(games, {i: {k: max(a[0] for a in v) for k, v in o.items()} for i, o in awards.items()})

    OUT.mkdir(parents=True, exist_ok=True)
    teasers = {}
    for g in sorted(games, key=lambda g: (g["date"], int(g["id"])), reverse=True):
        shown, award = pick(g, odd[g["id"]], awards[g["id"]], odd_rarity, award_rarity, name)
        if award:
            award["photo"] = photos.get(award["pid"]) or ""
        pids = {s[5] for s in g["shots"]} | {s[1] for s in g["shootout"]} | {p for x in g["goals"] for p in [x["pid"], *x["a"]]}
        pids |= {award["pid"], *award["with"]} if award else set()
        page = {k: g[k] for k in ("id", "season", "date", "teams", "final", "won", "extra", "end", "venue",
                                  "goals", "shots", "shootout", "sog")}
        page.update(
            crowd=None if g["preseason"] or not g["crowd"] else g["crowd"], preseason=g["preseason"],
            # None = the feed didn't count it that night.
            tape={k: v if k == "pim" or sum(v) else None for k, v in g["team"].items()},
            odd=shown, award=award, players={p: name(p) for p in sorted(pids, key=int)})
        (OUT / f"{g['id']}.json").write_text(
            json.dumps(page, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        if len(teasers) < TEASERS:
            teasers[g["id"]] = {"odd": shown[0]["text"], "award": award and award["title"],
                                "player": award and name(award["pid"])}
    (DATA / "json" / "pwhl_game_teasers.json").write_text(
        json.dumps(teasers, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {len(games)} game pages" + (f"; skipped, goals don't match the score: {', '.join(skipped)}" if skipped else ""))


if __name__ == "__main__":
    main()
