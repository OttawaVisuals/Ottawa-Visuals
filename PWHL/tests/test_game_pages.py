import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_game_pages as b  # noqa: E402

TEAMS = {("1", "10"): {"code": "OTT", "city": "Ottawa", "name": "Ottawa"},
         ("1", "20"): {"code": "TOR", "city": "Toronto", "name": "Toronto"}}
META = {"season_id": "1", "home_team_id": "10", "visiting_team_id": "20", "date_played": "2026-01-01"}
HOME, AWAY = "10", "20"


def event(kind, team, t, player="1", **extra):
    period = b.period_of(t)
    return {"event": kind, "team_id": team, "sec_from_start": str(t), "period_of_game": str(period),
            "time_of_period": b.clock(t - (period - 1) * 1200), "player_id": player, "goalie_id": "", "game_id": "1",
            "x_coord": "-60" if team == HOME else "60", "y_coord": "10", "goal": "TRUE" if kind == "goal" else "FALSE",
            "penalty_length": "", **extra}


def game(goals, away, home, extra=(), shots=()):
    events = [event("goal", team, t, player) for team, t, player in goals] + list(extra)
    summary = {"game_id": "1", "visitor_score": str(away), "home_score": str(home), "venue": "", "attendance": "",
               "game_length_seconds": "9000"}
    g = b.assemble(summary, META, events, [e for e in events if e["event"] == "goal"] + list(shots), [], TEAMS)
    if g:
        g["preseason"] = False
    return g


class GamePageTests(unittest.TestCase):
    name = staticmethod(lambda pid: f"P{pid}")

    def test_goals_must_match_the_score(self):
        self.assertIsNone(game([(HOME, 100, "1")], 0, 2))
        self.assertEqual(game([(HOME, 100, "1")], 0, 1)["won"], 1)

    def test_shootout_adds_one_goal_to_the_winner(self):
        shot = event("shootout", AWAY, 0, goal="TRUE")
        g = game([(HOME, 100, "1"), (AWAY, 200, "2")], 2, 1, [shot])
        self.assertEqual((g["extra"], g["won"]), ("SO", 0))
        self.assertIsNone(game([(HOME, 100, "1"), (AWAY, 200, "2")], 2, 1))

    def test_home_always_shoots_right(self):
        for flip in (1, -1):  # the feed's usual way round, then turned around
            shots = [event("shot", team, 50, x_coord=str(x * flip), y_coord=str(5 * flip))
                     for team, x in ((HOME, -60), (HOME, -70), (AWAY, 60), (AWAY, 70))]
            placed = b.place_shots(shots, HOME)
            self.assertTrue(all((s[2] > 0) == bool(s[1]) for s in placed))
            self.assertEqual({s[3] for s in placed}, {-5.0})

    def test_shots_after_the_end(self):
        late = [event("shot", AWAY, 3800, "9")]
        decided = game([(HOME, 100, "1")], 0, 1, shots=late)  # practice overtime
        self.assertEqual(decided["sog"], [0, 1])
        overtime = game([(HOME, 3700, "1")], 0, 1, shots=late)  # clock slip
        self.assertEqual([s[0] for s in overtime["shots"]], [3700, 3700])

    def test_end_of_a_period_belongs_to_it(self):
        self.assertEqual([b.period_of(t) for t in (0, 1200, 1201, 3600, 3601)], [1, 1, 2, 3, 4])

    def test_comeback_and_late_goals(self):
        g = game([(HOME, 100, "1"), (HOME, 500, "1"), (AWAY, 900, "2"), (AWAY, 1500, "3"), (AWAY, 3580, "4")], 3, 2)
        odd = b.odd_stats(g, self.name)
        self.assertEqual(odd["comeback"][0], 2)
        self.assertIn("P4 won it for Toronto with 0:20 left", odd["late_win"][1])
        self.assertNotIn("late_tie", odd)
        self.assertIn("P1 scored both of Ottawa's goals", odd["one_scorer"][1])

    def test_quick_goals_by_one_player_read_naturally(self):
        g = game([(HOME, 100, "1"), (HOME, 107, "1")], 0, 2)
        self.assertEqual(b.odd_stats(g, self.name)["pair"], (-7, "P1 scored twice in 7 seconds."))

    def test_rarity_leaves_out_preseason_and_untracked_games(self):
        def fake(i, hits, preseason=False):
            return {"id": i, "preseason": preseason, "team": {"hits": hits}}
        games = [fake("a", [5, 5]), fake("b", [0, 0]), fake("c", [20, 20]), fake("d", [50, 50], True)]
        r = b.Rarity(games, {g["id"]: {"hits": sum(g["team"]["hits"])} for g in games})
        self.assertEqual(r.of("hits", 40), (1, 2))
        self.assertEqual(r.of("hits", 100), (0, 2))


if __name__ == "__main__":
    unittest.main()
