import unittest

from backend.game_logic.match_manager import MatchManager


class TestMatchManager(unittest.TestCase):

    def setUp(self):

        self.match = MatchManager(
            total_overs=1,
            max_wickets=2
        )

    def test_start_match(self):

        result = self.match.start_match(
            toss_winner="Human",
            decision="bat"
        )

        self.assertEqual(
            result["batting_first"],
            "Human"
        )

    def test_invalid_toss_winner(self):

        with self.assertRaises(ValueError):

            self.match.start_match(
                toss_winner="Unknown",
                decision="bat"
            )

    def test_invalid_decision(self):

        with self.assertRaises(ValueError):

            self.match.start_match(
                toss_winner="Human",
                decision="field"
            )

    def test_first_innings_completion(self):

        self.match.start_match("Human", "bat")

        for _ in range(6):

            self.match.process_ball(1, 2)

        self.assertEqual(
            self.match.current_innings_number,
            2
        )

        self.assertEqual(self.match.target, 7)

    def test_second_innings_completion(self):

        self.match.start_match("Human", "bat")

        # First innings: 6 runs.
        for _ in range(6):

            self.match.process_ball(1, 2)

        # Second innings: 6 runs.
        for _ in range(6):

            self.match.process_ball(1, 2)

        self.assertTrue(
            self.match.is_match_completed
        )

        self.assertEqual(
            self.match.winner,
            "TIE"
        )

    def test_match_summary(self):

        self.match.start_match("Human", "bat")

        for _ in range(6):

            self.match.process_ball(1, 2)

        for _ in range(6):

            self.match.process_ball(1, 2)

        summary = self.match.get_match_summary()

        self.assertTrue(
            summary["is_match_completed"]
        )

    def test_toss_calculation_even_and_odd(self):

        from unittest.mock import patch

        with patch("backend.game_logic.match_manager.random.randint", return_value=3):
            res_even = self.match.perform_toss(human_move=5, toss_choice="even")
            self.assertEqual(res_even["human_move"], 5)
            self.assertEqual(res_even["ai_move"], 3)
            self.assertEqual(res_even["total"], 8)
            self.assertEqual(res_even["result"], "even")
            self.assertEqual(res_even["winner"], "Human")

        fresh = MatchManager(total_overs=1, max_wickets=2)
        with patch("backend.game_logic.match_manager.random.randint", return_value=4):
            res_odd = fresh.perform_toss(human_move=5, toss_choice="even")
            self.assertEqual(res_odd["total"], 9)
            self.assertEqual(res_odd["result"], "odd")
            self.assertEqual(res_odd["winner"], "AI")

    def test_toss_rejects_invalid_moves_and_duplicates(self):

        for bad_move in (0, 11, -1, True, "5"):
            with self.assertRaises(ValueError):
                self.match.perform_toss(human_move=bad_move, toss_choice="even")

        self.match.perform_toss(human_move=4, toss_choice="even")
        with self.assertRaises(RuntimeError):
            self.match.perform_toss(human_move=4, toss_choice="even")

    def test_toss_does_not_affect_match_score(self):

        toss = self.match.perform_toss(human_move=6, toss_choice="even")
        self.match.start_match(toss["winner"], "bat")
        self.assertEqual(self.match.current_innings.total_runs, 0)
        self.assertEqual(self.match.current_innings.wickets, 0)
        self.assertEqual(self.match.current_innings.balls_bowled, 0)


if __name__ == "__main__":
    unittest.main()
