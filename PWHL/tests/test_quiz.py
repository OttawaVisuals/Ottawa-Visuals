"""The answers are worked out again here from the raw files, not from Facts."""
import csv
import re
import sys
import unittest
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_quiz as b  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
START = date(2026, 12, 31)


def rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class QuizTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Sixty days of questions, so every kind comes up many times.
        facts, cls.quiz, used = b.Facts(DATA, START), {}, []
        for n in range(60):
            day = (START + timedelta(days=n)).isoformat()
            cls.quiz[day] = b.make_day(facts, day, set(used[-5 * b.NO_REPEAT:]))
            used += [q["key"] for q in cls.quiz[day]]
        cls.used = used
        cls.all = [q for qs in cls.quiz.values() for q in qs]
        cls.info = {f"{p['first_name']} {p['last_name']}": p for p in rows("pwhl_players_info.csv")}
        cls.games = {g["game_id"]: g for g in rows("pwhl_season_game_ids.csv")}
        cls.crowd = {g["game_id"]: g["attendance"] for g in rows("pwhl_game_summaries.csv")}
        cls.city = {t["team_id"]: t["team_city"] for t in rows("pwhl_teams.csv") if t["season_id"] == "11"}

    def kind(self, start):
        found = [q for q in self.all if q["key"].startswith(start + ":")]
        self.assertGreater(len(found), 4, start)
        return found

    def test_every_question_is_playable(self):
        for q in self.all:
            self.assertIn(q["answer"], range(len(q["options"])), q["text"])
            self.assertEqual(len(set(q["options"])), len(q["options"]), q["text"])
            self.assertNotIn("NA", re.findall(r"\w+", q["text"] + q["why"] + " ".join(q.get("clues", []))))

    def test_game_winners_match_the_official_score(self):
        for q in self.kind("game"):
            g = self.games[q["key"].split(":")[1]]
            won = g["home_team_id"] if int(g["home_score"]) > int(g["visiting_score"]) else g["visiting_team_id"]
            self.assertEqual(q["options"][q["answer"]].replace("Montreal", "Montréal"), self.city[won], q["text"])

    def test_crowds(self):
        for q in self.kind("crowd"):
            claim = int(re.search(r"More than ([\d,]+)", q["text"])[1].replace(",", ""))
            self.assertEqual(q["answer"] == 0, int(self.crowd[q["key"].split(":")[1]]) > claim, q["text"])

    def test_birthdays(self):
        for q in self.kind("birthday"):
            a, c = re.match(r"(.+) and (.+) were born", q["text"]).groups()
            self.assertEqual(q["answer"] == 0, self.info[a]["date_of_birth"] == self.info[c]["date_of_birth"], q["text"])

    def test_season_stats_match_the_game_logs(self):
        field = {"goals": "goals", "hits": "hits", "blocks": "shots_blocked_by_player", "shots": "shots", "assists": "assists"}
        total, seen = defaultdict(int), set()
        for r in rows("pwhl_player_game_logs.csv"):
            key = (r["season_id"], r["player_id"], r["game_id"])
            if key in seen or r["shots_against"] not in ("", "NA"):
                continue
            seen.add(key)
            for stat, column in field.items():
                total[r["season_id"], stat, r["player_id"]] += int(b.number(r[column]))
        checked = 0
        for q in self.kind("more"):
            _, sid, stat, *_ = q["key"].split(":")
            if stat in field:
                right, wrong = q["options"][q["answer"]], q["options"][1 - q["answer"]]
                self.assertGreater(total[sid, stat, self.info[right]["player_id"]],
                                   total[sid, stat, self.info[wrong]["player_id"]], q["text"])
                checked += 1
        self.assertGreater(checked, 10)

    def test_odd_one_out(self):
        # Regular seasons and playoffs from 2024 to 2026, by feed id. Four of
        # today's clubs had not started, so no question may name them.
        real = {"1", "3", "5", "6", "8", "9"}
        eight = {"Boston", "Minnesota", "Montréal", "New York", "Ottawa", "Seattle", "Toronto", "Vancouver"}
        clubs = defaultdict(set)
        for r in rows("pwhl_player_game_logs.csv"):
            if r["season_id"] in real:
                clubs[r["player_id"]].add(self.city[r["player_team"]])
        for q in self.kind("club"):
            city = q["key"].split(":")[1]
            self.assertIn(city, eight)
            self.assertNotRegex(q["why"], "Detroit|Hamilton|San Jose|Vegas")
            for i, name in enumerate(q["options"]):
                self.assertEqual(city in clubs[self.info[name]["player_id"]], i != q["answer"], (q["text"], name))
        for q in self.kind("from"):
            code = q["key"].split(":")[1]
            for i, name in enumerate(q["options"]):
                self.assertEqual(self.info[name]["hometown"].endswith(", " + code), i != q["answer"], (q["text"], name))

    def test_only_one_player_fits_the_clues(self):
        for q in self.kind("who"):
            fits = [n for n in q["options"] if self.info[n]["hometown"] in q["clues"][1]]
            self.assertEqual(fits, [q["options"][q["answer"]]], q["clues"])

    def test_answers_are_not_lopsided(self):
        for start in ("game", "crowd", "birthday", "name", "fast", "more"):
            first = sum(q["answer"] == 0 for q in self.kind(start))
            self.assertNotIn(first, (0, len(self.kind(start))), start)

    def test_subjects_do_not_come_back_soon(self):
        repeats = sum(k in self.used[max(0, i - 5 * 20):i] for i, k in enumerate(self.used))
        self.assertEqual(repeats, 0)

    def test_days_up_to_tomorrow_are_locked(self):
        first = b.build(DATA, START, {})
        self.assertEqual(first, b.build(DATA, START, first))
        marked = {"days": {d: [{**q, "text": "old"} for q in qs] for d, qs in first["days"].items()}, "used": first["used"]}
        later = b.build(DATA, START + timedelta(days=3), marked)["days"]
        old = [d for d, qs in later.items() if qs[0]["text"] == "old"]
        self.assertEqual(old, [(START + timedelta(days=n)).isoformat() for n in (1, 2, 3, 4)])
        self.assertEqual(len(later), b.PAST + b.AHEAD + 1)


if __name__ == "__main__":
    unittest.main()
