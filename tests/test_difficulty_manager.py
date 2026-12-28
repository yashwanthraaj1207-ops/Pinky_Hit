import unittest

from backend.ai_opponent.difficulty_manager import DifficultyManager


class TestDifficultyManager(unittest.TestCase):

    def setUp(self):

        self.manager = DifficultyManager("easy")

    # -----------------------------------------
    # TEST 1: DEFAULT DIFFICULTY
    # -----------------------------------------

    def test_default_difficulty(self):

        manager = DifficultyManager()

        self.assertEqual(
            manager.get_difficulty(),
            "easy"
        )

    # -----------------------------------------
    # TEST 2: SET MEDIUM
    # -----------------------------------------

    def test_set_medium(self):

        self.manager.set_difficulty("medium")

        self.assertTrue(self.manager.is_medium())

    # -----------------------------------------
    # TEST 3: SET HARD
    # -----------------------------------------

    def test_set_hard(self):

        self.manager.set_difficulty("hard")

        self.assertTrue(self.manager.is_hard())

    # -----------------------------------------
    # TEST 4: INVALID DIFFICULTY
    # -----------------------------------------

    def test_invalid_difficulty(self):

        with self.assertRaises(ValueError):

            self.manager.set_difficulty("extreme")

    # -----------------------------------------
    # TEST 5: GET SETTINGS
    # -----------------------------------------

    def test_get_settings(self):

        settings = self.manager.get_settings()

        self.assertEqual(
            settings["strategy"],
            "random"
        )

        self.assertFalse(settings["memory"])


if __name__ == "__main__":
    unittest.main()
