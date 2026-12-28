import unittest

from backend.game_logic.score_manager import ScoreManager


class TestScoreManager(unittest.TestCase):

    def setUp(self):

        self.manager = ScoreManager()

        self.innings_summary = {
            "batting_team": "Human",
            "bowling_team": "AI",
            "total_runs": 45,
            "wickets": 2,
            "overs": "5.0",
            "total_balls": 30,
            "target": None,
            "is_completed": True
        }

    def test_record_innings(self):

        self.manager.record_innings(
            1,
            self.innings_summary
        )

        self.assertIsNotNone(
            self.manager.get_innings_score(1)
        )

    def test_get_total_runs(self):

        self.manager.record_innings(
            1,
            self.innings_summary
        )

        self.assertEqual(
            self.manager.get_total_runs(1),
            45
        )

    def test_get_wickets(self):

        self.manager.record_innings(
            1,
            self.innings_summary
        )

        self.assertEqual(
            self.manager.get_wickets(1),
            2
        )

    def test_get_scoreboard(self):

        self.manager.record_innings(
            1,
            self.innings_summary
        )

        scoreboard = self.manager.get_scoreboard()

        self.assertEqual(scoreboard[1]["runs"], 45)
        self.assertEqual(scoreboard[1]["wickets"], 2)

    def test_invalid_innings(self):

        with self.assertRaises(ValueError):

            self.manager.record_innings(
                3,
                self.innings_summary
            )


if __name__ == "__main__":
    unittest.main()