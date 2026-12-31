import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_calendars as b  # noqa: E402
import check_data  # noqa: E402
from pwhl_schedule import arena, start_time  # noqa: E402

TEAMS = {("11", "5"): {"team_city": "Ottawa"}, ("11", "3"): {"team_city": "Montréal"}}


def game(status="7:00 pm EST", **extra):
    return {"season_id": "11", "game_id": "9", "date_played": "2027-01-02", "game_status": status, "is_final": "FALSE",
            "home_team_id": "5", "visiting_team_id": "3", "venue": "Canadian Tire Centre | Ottawa", **extra}


class CalendarTests(unittest.TestCase):
    def iso(self, **row):
        t = start_time({"date_played": "2027-01-02", **row})
        return t and t.strftime("%Y-%m-%dT%H:%M")

    def test_eastern_times_become_utc(self):
        self.assertEqual(self.iso(game_status="7:00 pm EST"), "2027-01-03T00:00")
        self.assertEqual(self.iso(game_status="12:30 pm EST"), "2027-01-02T17:30")
        self.assertEqual(self.iso(date_played="2027-04-03", game_status="3:00 pm EDT"), "2027-04-03T19:00")

    def test_finished_games_keep_their_time(self):
        self.assertEqual(self.iso(game_status="Final OT", start_time="7:00 pm EST"), "2027-01-03T00:00")

    def test_unannounced_time_is_not_midnight(self):
        self.assertIsNone(self.iso(game_status="TBD", start_time="12:00 am EST"))
        self.assertIsNone(self.iso(game_status="In Progress"))
        lines = b.event(game("TBD", start_time="12:00 am EST"), TEAMS, "S")
        self.assertIn("DTSTART;VALUE=DATE:20270102", lines)
        self.assertIn("SUMMARY:Montréal at Ottawa (PWHL)\\, time to be announced", lines)

    def test_unknown_arena_is_left_out(self):
        self.assertEqual(arena({"venue": "TBD"}), "")
        self.assertEqual(arena({}), "")
        self.assertEqual(arena(game()), "Canadian Tire Centre, Ottawa")

    def test_file_lines_are_short_and_end_the_right_way(self):
        text = b.calendar("Montréal " * 20, [game()], TEAMS, "20261204T000000Z")
        self.assertEqual(text.count("\n"), text.count("\r\n"))
        self.assertTrue(all(len(line.encode("utf-8")) <= 75 for line in text.split("\r\n")))
        self.assertIn("X-WR-CALNAME:" + "Montréal " * 20, text.replace("\r\n ", ""))

    def test_check_notices_a_moved_game(self):
        import tempfile
        d = {"seasons": [{"season_id": "11", "career": "1", "playoff": "0", "start_date": "2026-12-04"}]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "all.ics").write_text(b.calendar("x", [game()], TEAMS, "S"), encoding="utf-8", newline="")
            for status, warnings in (("7:00 pm EST", 0), ("8:00 pm EST", 1), ("soon", 1)):
                rep = check_data.Report()
                check_data.check_calendars({**d, "games": [game(status)]}, rep, path, date(2027, 1, 1))
                self.assertEqual(len(rep.warnings), warnings, status)


if __name__ == "__main__":
    unittest.main()
