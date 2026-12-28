import unittest

from backend.game_logic.innings_manager import InningsManager


class TestInningsManager(unittest.TestCase):

    def setUp(self):

        self.innings = InningsManager(
            batting_team="Human",
            bowling_team="AI",
            total_overs=5,
            max_wickets=10
        )

    # -----------------------------------------
    # TEST 1: NORMAL RUN SCORING
    # -----------------------------------------

    def test_run_scoring(self):

        result = self.innings.process_ball(5, 3)

        self.assertEqual(result["runs_scored"], 5)
        self.assertEqual(self.innings.total_runs, 5)

    # -----------------------------------------
    # TEST 2: WICKET
    # -----------------------------------------

    def test_wicket(self):

        result = self.innings.process_ball(6, 6)

        self.assertTrue(result["is_out"])
        self.assertEqual(self.innings.wickets, 1)
        self.assertEqual(self.innings.total_runs, 0)

    # -----------------------------------------
    # TEST 3: OVER CALCULATION
    # -----------------------------------------

    def test_over_calculation(self):

        for _ in range(6):
            self.innings.process_ball(1, 2)

        self.assertEqual(self.innings.get_overs(), "1.0")

    # -----------------------------------------
    # TEST 4: INNINGS COMPLETION
    # -----------------------------------------

    def test_over_completion(self):

        innings = InningsManager(
            batting_team="Human",
            bowling_team="AI",
            total_overs=1
        )

        for _ in range(6):
            innings.process_ball(1, 2)

        self.assertTrue(innings.is_completed)

    # -----------------------------------------
    # TEST 5: TARGET COMPLETION
    # -----------------------------------------

    def test_target_completion(self):

        innings = InningsManager(
            batting_team="Human",
            bowling_team="AI",
            total_overs=5,
            target=5
        )

        innings.process_ball(5, 3)

        self.assertTrue(innings.is_completed)

    # -----------------------------------------
    # TEST 6: SUMMARY
    # -----------------------------------------

    def test_summary(self):

        self.innings.process_ball(4, 2)

        summary = self.innings.get_summary()

        self.assertEqual(summary["total_runs"], 4)
        self.assertEqual(summary["wickets"], 0)

        # -----------------------------------------
    # TEST 7: PREVENT BALL AFTER COMPLETION
    # -----------------------------------------

    def test_ball_after_innings_completion(self):

        innings = InningsManager(
            batting_team="Human",
            bowling_team="AI",
            total_overs=1
        )

        for _ in range(6):
            innings.process_ball(1, 2)

        with self.assertRaises(RuntimeError):
            innings.process_ball(1, 2)

if __name__ == "__main__":
    unittest.main()
