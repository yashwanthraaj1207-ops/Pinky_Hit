import unittest

from backend.communication.game_controller import GameController


class TestGameController(unittest.TestCase):

    def setUp(self):

        self.controller = GameController(
            difficulty="easy",
            total_overs=1,
            max_wickets=2
        )

    def test_start_match(self):

        result = self.controller.start_match(
            "Human",
            "bat"
        )

        self.assertTrue(self.controller.is_started)

        self.assertEqual(
            result["batting_first"],
            "Human"
        )

    def test_play_without_starting(self):

        with self.assertRaises(RuntimeError):

            self.controller.play_ball(5)

    def test_human_batting(self):

        self.controller.start_match("Human", "bat")

        result = self.controller.play_ball(5)

        self.assertEqual(result["human_move"], 5)

        self.assertIn(result["ai_move"], range(1, 12))

    def test_ai_batting(self):

        self.controller.start_match("Human", "bowl")

        result = self.controller.play_ball(5)

        self.assertEqual(result["human_move"], 5)

        self.assertIn(result["ai_move"], range(1, 12))

    def test_invalid_human_move(self):

        self.controller.start_match("Human", "bat")

        with self.assertRaises(ValueError):

            self.controller.play_ball(15)

    def test_invalid_difficulty_after_start(self):

        self.controller.start_match("Human", "bat")

        with self.assertRaises(RuntimeError):

            self.controller.set_difficulty("hard")

    def test_toss_not_recorded_in_ai_history_and_resets_cleanly(self):

        result = self.controller.start_match_after_toss(
            human_move=5,
            toss_choice="even",
            human_decision="bat"
        )
        self.assertEqual(result["toss"]["total"], result["toss"]["human_move"] + result["toss"]["ai_move"])
        self.assertEqual(len(self.controller.ai.strategy_engine.human_history), 0)

        with self.assertRaises(RuntimeError):
            self.controller.perform_toss(5, "even")

        self.controller.reset()
        self.assertIsNone(self.controller.match.toss_result)
        self.assertFalse(self.controller.is_started)


if __name__ == "__main__":
    unittest.main()