import unittest

from ai_opponent.strategy_engine import StrategyEngine


class TestStrategyEngine(unittest.TestCase):

    def setUp(self):

        self.engine = StrategyEngine("easy")

    # -----------------------------------------
    # TEST 1: EASY MODE
    # -----------------------------------------

    def test_easy_mode(self):

        move = self.engine.generate_move("batting")

        self.assertIn(move, range(1, 12))

    # -----------------------------------------
    # TEST 2: MEDIUM MODE
    # -----------------------------------------

    def test_medium_prediction(self):

        self.engine.set_difficulty("medium")

        for _ in range(5):
            self.engine.observe_human_move(6)

        for _ in range(2):
            self.engine.observe_human_move(3)

        prediction = self.engine.predict_human_move()

        self.assertEqual(prediction, 6)

    # -----------------------------------------
    # TEST 3: HARD MODE
    # -----------------------------------------

    def test_hard_prediction(self):

        self.engine.set_difficulty("hard")

        for _ in range(5):
            self.engine.observe_human_move(3)

        for _ in range(3):
            self.engine.observe_human_move(8)

        prediction = self.engine.predict_human_move()

        self.assertEqual(prediction, 8)

    # -----------------------------------------
    # TEST 4: AI BATTING
    # -----------------------------------------

    def test_ai_batting(self):

        self.engine.set_difficulty("medium")

        self.engine.observe_human_move(5)

        move = self.engine.generate_move("batting")

        self.assertIn(move, range(1, 12))

    # -----------------------------------------
    # TEST 5: AI BOWLING
    # -----------------------------------------

    def test_ai_bowling(self):

        self.engine.set_difficulty("medium")

        self.engine.observe_human_move(7)

        move = self.engine.generate_move("bowling")

        self.assertEqual(move, 7)

    # -----------------------------------------
    # TEST 6: INVALID ROLE
    # -----------------------------------------

    def test_invalid_role(self):

        with self.assertRaises(ValueError):

            self.engine.generate_move("fielding")

    # -----------------------------------------
    # TEST 7: INVALID HUMAN MOVE
    # -----------------------------------------

    def test_invalid_human_move(self):

        with self.assertRaises(ValueError):

            self.engine.observe_human_move(15)

    # -----------------------------------------
    # TEST 8: RESET HISTORY
    # -----------------------------------------

    def test_reset_history(self):

        self.engine.observe_human_move(5)

        self.engine.reset_history()

        self.assertEqual(
            len(self.engine.human_history),
            0
        )


if __name__ == "__main__":
    unittest.main()