"""Regression checks for publication errors; run after the JSON builders."""

import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "PWHL/scripts"))
from build_models import fix_goal_onice, line_combos
from build_pwhl_recap import playoff_status
from pwhl_stats import build_leaders, build_team_players, deduplicate_season_stats, latest_clubs, latest_numbers, unique_shots


def stat(code, **values):
    return {"season_id": "8", "season_name": "2025-26 Regular Season",
            "stat_type": "regular", "player_id": "115", "team_code": code,
            "games_played": "5", "ice_time": "3000", "goals": "1",
            "assists": "2", "points": "3", "shots": "10", **values}


def shot(event="shot", **values):
    return {"game_id": "1", "period_of_game": "1", "time_of_period": "2:00",
            "player_id": "115", "event": event, "goal": "FALSE",
            "x_coord": "20", "y_coord": "10", **values}


class CountingRules(unittest.TestCase):
    def test_duplicate_alias_does_not_erase_an_identical_second_club(self):
        ott, van = stat("OTT"), stat("VAN")
        rows = deduplicate_season_stats([stat("NA"), ott, van, ott,
                                         stat("OTT", season_name="Total")])
        self.assertEqual([r["team_code"] for r in rows], ["OTT", "VAN"])
        self.assertEqual(build_leaders(rows, {})["8"]["points"][0]["points"], 6)

    def test_latest_club_follows_roster_then_newest_game(self):
        seasons = [{"season_id": "1", "start_date": "2024-01-01"},
                   {"season_id": "2", "start_date": "2023-11-01"},  # preseason has the higher id
                   {"season_id": "8", "start_date": "2025-11-21"}]
        teams = [{"season_id": s, "team_id": t, "team_code": c}
                 for s in ("1", "2", "8") for t, c in (("1", "BOS"), ("5", "OTT"))]
        roster = lambda pid, sid, tid: {"player_id": pid, "season_id": sid, "team_id": tid}
        game = lambda pid, sid, tid, day, gid: {"player_id": pid, "season_id": sid, "player_team": tid,
                                                "date_played": day, "game_id": gid}
        clubs = latest_clubs(
            seasons, teams,
            [roster("moved", "2", "1"), roster("moved", "1", "5"),
             roster("traded", "8", "1"), roster("traded", "8", "5")],
            [game("moved", "2", "1", "2023-12-05", "78"),
             game("traded", "8", "5", "2025-12-01", "9"), game("traded", "8", "1", "2026-02-01", "10"),
             game("unlisted", "8", "5", "2025-12-01", "9")])
        self.assertEqual(clubs, {"moved": "OTT", "traded": "BOS", "unlisted": "OTT"})

    def test_goal_at_a_line_change_counts_for_one_line_only(self):
        # The feed lists both the line going off (1-5) and the one coming on (6-10).
        slots = ("one", "two", "three", "four", "five")
        both, defenders = "1,2,3,4,5,6,7,8,9,10", "11,12,13,14,15"
        row = {"game_id": "1", "sec_from_start": "600", "player_id": "1", "goal": "TRUE",
               "team_id": "A", "home_team_id": "A", "period_of_game": "1",
               "on_ice_home": both, "on_ice_away": defenders}
        for n, on, against in zip(slots, range(1, 6), range(11, 16)):
            row[f"plus_player_{n}_id"], row[f"minus_player_{n}_id"] = str(on), str(against)
        shot, goal = {**row, "event": "shot"}, {**row, "event": "goal"}
        fix_goal_onice([shot, goal])
        self.assertEqual(shot["on_ice_home"], "1,2,3,4,5")

        # Both lines play enough to be listed; only the first gets the goal.
        play = lambda t, home: (t, 0, {"on_ice_home": home, "on_ice_away": defenders, "period_of_game": "1"})
        games = {"1": {"season_id": "8", "home": "A", "away": "B", "events": [
            play(0, "1,2,3,4,5"), play(1300, "1,2,3,4,5"), play(1301, "6,7,8,9,10"), play(2700, "6,7,8,9,10")]}}
        scored = {"season_id": "8", "team_id": "A", "home": "A", "opp_id": "B", "xg": 0.1, "goal": 1,
                  "on_home": shot["on_ice_home"].split(","), "on_away": defenders.split(",")}
        info = {str(p): {"position": "LD" if p % 5 in (4, 0) else "C"} for p in range(1, 16)}
        teams = line_combos(games, [scored], set(), info, str, {}, ["8"])["8"]
        for kind in ("trios", "pairs"):
            self.assertEqual(len(teams["A"][kind]), 2)
            self.assertEqual(sum(u["gf"] for u in teams["A"][kind]), 1)
            self.assertEqual(sum(u["ga"] for u in teams["B"][kind]), 1)

    def test_replay_only_marks_certain_playoff_places(self):
        team = lambda code, p, gp: {"team": code, "p": p, "gp": gp}
        lead, mid, last = team("A", 20, 8), team("B", 10, 8), team("C", 3, 8)
        ten = dict.fromkeys("ABC", 10)
        self.assertEqual(playoff_status(lead, [mid, last], 1, ten), "in")   # B can reach 16
        self.assertEqual(playoff_status(last, [lead, mid], 1, ten), "out")  # C can reach 9
        self.assertEqual(playoff_status(lead, [mid, last], 1, dict.fromkeys("ABC", 12)), "")  # B can reach 22
        self.assertEqual(playoff_status(mid, [lead, last], 2, ten), "in")

    def test_latest_number_follows_newest_roster_and_club(self):
        seasons = [{"season_id": "1", "start_date": "2024-01-01"},
                   {"season_id": "2", "start_date": "2023-11-01"}]
        teams = [{"season_id": s, "team_id": t, "team_code": c}
                 for s in ("1", "2") for t, c in (("1", "BOS"), ("5", "OTT"))]
        row = lambda pid, sid, tid, number: {"player_id": pid, "season_id": sid, "team_id": tid,
                                             "tp_jersey_number": number}
        rosters = [row("moved", "1", "5", "24"), row("moved", "2", "1", "9"),
                   row("traded", "1", "1", "25"), row("traded", "1", "5", "24"),
                   row("blank", "1", "5", ""), row("blank", "2", "5", "7")]
        clubs = {"moved": "OTT", "traded": "BOS", "blank": "OTT"}
        self.assertEqual(latest_numbers(seasons, teams, rosters, clubs),
                         {"moved": "24", "traded": "25", "blank": "7"})

    def test_faceoff_percentage_uses_attempts_not_average_percentages(self):
        rows = [stat("OTT", faceoff_wins="1", faceoff_attempts="2"),
                stat("VAN", faceoff_wins="9", faceoff_attempts="10")]
        result = build_leaders(rows, {})["8"]["faceoff_pct"][0]
        self.assertAlmostEqual(result["faceoff_pct"], 100 * 10 / 12)
        self.assertEqual(result["gp"], 10)

    def test_goalies_are_split_by_club_and_excluded_from_skater_leaders(self):
        rows = [stat("OTT", shots_against="20", goals_against="1", shutouts="0"),
                stat("VAN", shots_against="30", goals_against="0", shutouts="1")]
        result = build_team_players(rows, {})["8"]
        self.assertEqual(result["skaters"], [])
        self.assertEqual([(r["team_code"], r["sa"], r["so"]) for r in result["goalies"]],
                         [("OTT", 20, 0), ("VAN", 30, 1)])
        self.assertEqual(build_leaders(rows, {}), {})

    def test_goal_pair_is_one_shot_and_goal_only_event_survives(self):
        rows = [shot(goal="TRUE"), shot("goal", goal="TRUE"),
                shot("goal", time_of_period="3:00", goal="TRUE")]
        result = unique_shots(rows)
        self.assertEqual(len(result), 2)
        self.assertEqual(sum(r["goal"] == "TRUE" for r in result), 2)

    def test_saved_and_scoring_shots_at_same_clock_are_not_two_goals(self):
        result = unique_shots([shot(), shot(goal="TRUE"), shot("goal", goal="TRUE")])
        self.assertEqual(len(result), 2)
        self.assertEqual(sum(r["goal"] == "TRUE" for r in result), 1)

    def test_missing_shot_coordinates_can_come_from_matching_goal(self):
        source = shot(goal="TRUE", x_coord="NA", y_coord="NA")
        result = unique_shots([source, shot("goal", goal="TRUE")])
        self.assertEqual((result[0]["x_coord"], result[0]["y_coord"]), ("20", "10"))
        self.assertEqual(source["x_coord"], "NA")


class PublishedRegressions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ROOT / "PWHL/data"

    def read(self, name):
        return json.loads((self.data / "json" / f"pwhl_{name}.json").read_text(encoding="utf-8"))

    def test_cava_club_splits_and_vanisova_franchise_totals(self):
        seasons = self.read("team_players")
        cava = {r["team_code"]: (r["gp"], r["points"])
                for r in seasons["8"]["skaters"] if r["player_id"] == "115"}
        self.assertEqual(cava, {"OTT": (17, 4), "VAN": (13, 5)})
        vanisova = [r for sid in ("1", "5", "8") for r in seasons[sid]["skaters"]
                    if r["player_id"] == "161" and r["team_code"] == "OTT"]
        self.assertEqual((sum(r["gp"] for r in vanisova), sum(r["points"] for r in vanisova)), (36, 24))

    def test_eldridge_is_in_home_points_leaders_once(self):
        rows = self.read("leaders")["8"]["points"]
        eldridge = [r for r in rows if r["player_id"] == "36"]
        self.assertEqual(len(eldridge), 1)
        self.assertEqual((eldridge[0]["points"], eldridge[0]["gp"]), (23, 30))
        self.assertEqual(set(eldridge[0]["team_codes"]), {"SEA", "BOS"})

    def test_leaderboards_have_one_row_per_player(self):
        for season in self.read("leaders").values():
            for rows in season.values():
                ids = [r["player_id"] for r in rows]
                self.assertEqual(len(ids), len(set(ids)))

    def test_shot_totals_reconcile_to_source_goal_records(self):
        path = self.data / "pwhl_pbp.csv"
        if not path.exists():
            self.skipTest("Optional play-by-play cache unavailable")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            raw_goals = sum(r["event"] == "goal" for r in csv.DictReader(stream))
        events = self.read("events")
        self.assertEqual(sum(events["goals_by_period"].values()), raw_goals)
        self.assertEqual(events["event_counts"]["goal"], raw_goals)
        self.assertEqual(sum(events["shots_by_period"].values()),
                         events["event_counts"]["shot"] + raw_goals)
        self.assertLessEqual(sum(c["goals"] for c in self.read("shot_map")["cells"]), raw_goals)

    def test_scorer_count_excludes_players_with_zero_points(self):
        montreal = next(r for r in self.read("team_awards")["by_season"]["8"] if r["code"] == "MTL")
        self.assertEqual(montreal["scorers"], 21)

    def test_current_roster_has_catalog_season_name(self):
        roster = self.read("rosters")
        with (self.data / "pwhl_seasons.csv").open(encoding="utf-8-sig", newline="") as stream:
            catalog = {r["season_id"]: r["season_name"] for r in csv.DictReader(stream)}
        self.assertEqual(roster["season"], catalog[roster["season_id"]])


if __name__ == "__main__":
    unittest.main()
