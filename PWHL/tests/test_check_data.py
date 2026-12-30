"""The publish check must stop each kind of bad data it was built for."""

import copy
import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_data as cd  # noqa: E402

SLOTS = cd.SLOTS


def good():
    """One finished 1-0 game: player 1 scores, player 2 assists."""
    goal = {"game_id": "7", "event": "goal", "player_id": "1", "player_two_id": "2", "player_three_id": "NA",
            "time_of_period": "5:00", "period_of_game": "1", "on_ice_home": "1,2,3", "on_ice_away": "4,5,6"}
    for n, plus, minus in zip(SLOTS, ("1", "2", "3", "", ""), ("4", "5", "6", "", "")):
        goal[f"plus_player_{n}_id"], goal[f"minus_player_{n}_id"] = plus, minus
    log = lambda pid, team, g, a: {"season_id": "8", "game_id": "7", "player_id": pid, "player_team": team,
                                   "goals": g, "assists": a, "points": str(int(g) + int(a))}
    stat = lambda pid, team, g, a: {**log(pid, team, g, a), "team_code": team, "season_name": "Regular"}
    return {
        "games": [{"game_id": "7", "season_id": "8", "date_played": "2026-01-01", "game_status": "Final",
                   "is_final": "TRUE", "home_score": "1", "visiting_score": "0"}],
        "seasons": [{"season_id": "8", "career": "1", "playoff": "0", "start_date": "2025-11-21"}],
        "summaries": [{"game_id": "7", "is_final": "TRUE", "home_score": "1", "visitor_score": "0"}],
        "logs": [log("1", "A", "1", "0"), log("2", "A", "0", "1"), log("4", "B", "0", "0")],
        "stats": [stat("1", "A", "1", "0"), stat("2", "A", "0", "1"), stat("4", "B", "0", "0")],
        "info": [], "teams": [], "rosters": [], "pbp": [goal, {**goal, "event": "shot"}],
    }


def run(d):
    rep = cd.Report()
    cd.check_complete(d, rep, date(2026, 1, 10))
    cd.check_on_ice(d, rep)
    cd.check_agreement(d, rep)
    return rep


class PublishCheck(unittest.TestCase):
    def stops(self, d, text):
        self.assertTrue(any(text in f for f in run(d).failures), run(d).failures)

    def test_good_data_passes(self):
        rep = run(good())
        self.assertEqual((rep.failures, rep.warnings), ([], []))

    def test_missing_play_by_play_or_club_stops(self):
        d = good(); d["pbp"] = []
        self.stops(d, "has play-by-play")
        d = good(); d["logs"].pop()
        self.stops(d, "stats for both clubs")

    def test_player_lists_run_together_stop(self):
        d = good()
        for r in d["pbp"]:
            r["on_ice_home"] = "6121878243246"
        self.stops(d, "not run together")
        self.stops(d, "readable this season")

    def test_double_counting_stops(self):
        d = good(); d["logs"].append(copy.copy(d["logs"][0]))
        self.stops(d, "counted twice in a game")
        d = good(); d["pbp"][0]["plus_player_four_id"] = "1"
        self.stops(d, "credited twice on one goal")

    def test_wrong_score_stops(self):
        d = good(); d["games"][0]["home_score"] = "2"
        self.stops(d, "add up to the final score")

    def test_shootout_goal_is_not_an_error(self):
        d = good(); d["games"][0].update(home_score="2", game_status="Final SO"); d["summaries"][0]["home_score"] = "2"
        self.assertEqual(run(d).failures, [])

    def test_one_moved_assist_only_warns(self):
        d = good(); d["pbp"][0]["player_two_id"] = "3"
        rep = run(d)
        self.assertEqual(rep.failures, [])
        self.assertTrue(any("match the play-by-play" in w for w in rep.warnings))

    def test_season_missing_from_origins_map_stops(self):
        d = good()
        d["seasons"][0]["season_name"] = "2025-26"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pwhl_origins_map.json"
            places = [{"name": "A", "count": 3, "coordinates": [1, 2]}]
            for seasons, failures in (({}, 1), ({"8": {"players": 3, "places": places}}, 0)):
                path.write_text(json.dumps({"seasons": seasons}))
                rep = cd.Report()
                cd.check_origins_map(d, rep, Path(tmp))
                self.assertEqual(len(rep.failures), failures)

    def test_reformatted_birthplace_stops(self):
        player = {"player_id": "1", "player_name": "A", "birthplace": "Toronto, Ontario, Canada"}
        rep = cd.Report()
        cd.check_places(rep, [player], [{**player, "birthplace": "Toronto, ON, Ontario, Canada"}],
                        {player["birthplace"]: {}})
        self.assertEqual(len(rep.failures), 1)

    def test_shrunken_or_missing_file_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pwhl_lines.json"
            path.write_text("x" * 54)
            rep = cd.Report()
            cd.check_shrink(rep, {path.as_posix(): 35389, os.path.join(tmp, "gone.json"): 900}, None)
        self.assertEqual(len(rep.failures), 1)
        self.assertIn("fell from 35,389 to 54", rep.failures[0])
        self.assertIn("gone.json is gone", rep.failures[0])


if __name__ == "__main__":
    unittest.main()
