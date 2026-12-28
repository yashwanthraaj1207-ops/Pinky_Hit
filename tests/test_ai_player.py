import unittest

from backend.ai_opponent.ai_player import AIPlayer


class TestAIPlayer(unittest.TestCase):

    def setUp(self):

        self.ai = AIPlayer("easy")

    # -----------------------------------------
    # TEST 1: INITIALIZATION
    # -----------------------------------------

    def test_initialization(self):

        self.assertEqual(self.ai.name, "AI")

        self.assertEqual(
            self.ai.get_difficulty(),
            "easy"
        )

        self.assertTrue(self.ai.is_active)

    # -----------------------------------------
    # TEST 2: CHANGE DIFFICULTY
    # -----------------------------------------

    def test_set_difficulty(self):

        self.ai.set_difficulty("hard")

        self.assertEqual(
            self.ai.get_difficulty(),
            "hard"
        )

    # -----------------------------------------
    # TEST 3: AI BATTING
    # -----------------------------------------

    def test_batting_move(self):

        move = self.ai.bat()

        self.assertIn(move, range(1, 12))

    # -----------------------------------------
    # TEST 4: AI BOWLING
    # -----------------------------------------

    def test_bowling_move(self):

        move = self.ai.bowl()

        self.assertIn(move, range(1, 12))

    # -----------------------------------------
    # TEST 5: OBSERVE HUMAN MOVE
    # -----------------------------------------

    def test_observe_human_move(self):

        self.ai.observe_human_move(5)

        self.assertEqual(
            len(self.ai.strategy_engine.human_history),
            1
        )

    # -----------------------------------------
    # TEST 6: RESET MEMORY
    # -----------------------------------------

    def test_reset(self):

        self.ai.observe_human_move(5)

        self.ai.reset()

        self.assertEqual(
            len(self.ai.strategy_engine.human_history),
            0
        )

    # -----------------------------------------
    # TEST 7: DEACTIVATE AI
    # -----------------------------------------

    def test_deactivate(self):

        self.ai.deactivate()

        with self.assertRaises(RuntimeError):
            self.ai.bat()

    # -----------------------------------------
    # TEST 8: ACTIVATE AI
    # -----------------------------------------

    def test_activate(self):

        self.ai.deactivate()

        self.ai.activate()

        self.assertTrue(self.ai.is_active)

        move = self.ai.bat()

        self.assertIn(move, range(1, 12))

    # -----------------------------------------
    # TEST 9: INVALID HUMAN MOVE
    # -----------------------------------------

    def test_invalid_human_move(self):

        with self.assertRaises(ValueError):

            self.ai.observe_human_move(15)

    # -----------------------------------------
    # TEST 10: PLAYER INFORMATION
    # -----------------------------------------

    def test_player_info(self):

        self.ai.observe_human_move(7)

        info = self.ai.get_player_info()

        self.assertEqual(info["name"], "AI")

        self.assertEqual(info["observed_moves"], 1)


if __name__ == "__main__":
    unittest.main()