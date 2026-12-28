import unittest

from backend.game_logic.game_logic import GameLogic


class TestGameLogic(unittest.TestCase):

    def test_normal_runs(self):

        result = GameLogic.calculate_runs(5, 3)

        self.assertEqual(result["runs"], 5)
        self.assertFalse(result["is_out"])

    def test_player_out(self):

        result = GameLogic.calculate_runs(7, 7)

        self.assertEqual(result["runs"], 0)
        self.assertTrue(result["is_out"])

    def test_dot_gesture(self):

        result = GameLogic.calculate_runs(11, 4)

        self.assertEqual(result["runs"], 4)
        self.assertFalse(result["is_out"])

    def test_bowler_dot(self):

        result = GameLogic.calculate_runs(3, 11)

        self.assertEqual(result["runs"], 3)
        self.assertFalse(result["is_out"])

    def test_both_dot(self):

        result = GameLogic.calculate_runs(11, 11)

        self.assertTrue(result["is_out"])


if __name__ == "__main__":
    unittest.main()