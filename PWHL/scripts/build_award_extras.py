"""Add streak and clock fields to the per-player award rows.

Runs right after build_dashboard_json.py: it reads PWHL/data/json/pwhl_awards.json,
adds the fields below to every (season, player) row, and writes the file back.
Re-running is safe (fields are overwritten, not accumulated).

Fields added to each row
  point_streak   longest run of consecutive games with a point
  cold_streak    longest run of consecutive games without a point
  fastest_goal_s earliest goal after a period's opening faceoff, in seconds (None if no goals)
  buzzer_goals   goals scored in the last 30 seconds of a regulation period
  ot_goals       overtime goals (shootouts excluded; they are a separate feed event)

Game-log streaks use each player's games in date order within the season.
Clock fields need pwhl_pbp.csv; without it they are left as None so the page
simply omits those awards (pwhl_pbp.csv is cached in CI, not committed).
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
AWARDS = DATA / "json" / "pwhl_awards.json"
BUZZER_SECONDS = 30
PERIOD_SECONDS = 20 * 60


def rows(name):
    with (DATA / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def num(text):
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return 0


def longest(flags):
    best = run = 0
    for flag in flags:
        run = run + 1 if flag else 0
        best = max(best, run)
    return best


def elapsed_seconds(text):
    try:
        m, s = text.split(":")
        return int(m) * 60 + int(s)
    except (ValueError, AttributeError):
        return None


def main():
    awards = json.loads(AWARDS.read_text(encoding="utf-8"))

    games = defaultdict(dict)  # (sid, pid) -> {game_id: (date, points)}
    for g in rows("pwhl_player_game_logs.csv"):
        if g.get("goalie") == "1" or not g.get("player_id"):
            continue
        games[(g["season_id"], g["player_id"])][g["game_id"]] = (
            g.get("date_played", ""), num(g.get("goals")) + num(g.get("assists")))

    season_of_game = {g["game_id"]: g["season_id"] for g in rows("pwhl_game_summaries.csv")}
    pbp_path = DATA / "pwhl_pbp.csv"
    clock = defaultdict(lambda: {"fastest": None, "buzzer": 0, "ot": 0})
    have_pbp = pbp_path.exists()
    if have_pbp:
        with pbp_path.open(newline="", encoding="utf-8-sig") as f:
            for e in csv.DictReader(f):
                if e.get("event") != "goal" or e.get("player_id") in (None, "", "NA"):
                    continue
                sid = season_of_game.get(e.get("game_id"))
                secs = elapsed_seconds(e.get("time_of_period", ""))
                period = num(e.get("period_of_game"))
                if not sid or secs is None or period < 1:
                    continue
                c = clock[(sid, e["player_id"])]
                c["fastest"] = secs if c["fastest"] is None else min(c["fastest"], secs)
                if period <= 3 and secs >= PERIOD_SECONDS - BUZZER_SECONDS:
                    c["buzzer"] += 1
                if period >= 4:
                    c["ot"] += 1

    for sid, season_rows in awards.items():
        for r in season_rows:
            key = (sid, r["player_id"])
            ordered = [v for _, v in sorted(games.get(key, {}).items(), key=lambda kv: (kv[1][0], int(kv[0])))]
            r.pop("clean_streak", None)  # earlier draft field, superseded by Fair-Play
            r["point_streak"] = longest(p > 0 for _, p in ordered)
            r["cold_streak"] = longest(p == 0 for _, p in ordered)
            if have_pbp:
                c = clock.get(key)
                r["fastest_goal_s"] = c["fastest"] if c else None
                r["buzzer_goals"] = c["buzzer"] if c else 0
                r["ot_goals"] = c["ot"] if c else 0
            else:
                r["fastest_goal_s"] = r["buzzer_goals"] = r["ot_goals"] = None

    AWARDS.write_text(json.dumps(awards, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"updated {sum(len(v) for v in awards.values())} award rows; play-by-play {'used' if have_pbp else 'missing'}")


if __name__ == "__main__":
    main()
