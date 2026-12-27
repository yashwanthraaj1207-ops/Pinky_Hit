class DifficultyManager:

    DIFFICULTIES = ["easy", "medium", "hard"]

    def __init__(self, difficulty="easy"):

        self.set_difficulty(difficulty)

    # -----------------------------------------
    # 1. SET DIFFICULTY
    # -----------------------------------------

    def set_difficulty(self, difficulty):

        difficulty = difficulty.lower()

        if difficulty not in self.DIFFICULTIES:
            raise ValueError(
                "Invalid difficulty! Choose easy, medium or hard."
            )

        self.difficulty = difficulty

    # -----------------------------------------
    # 2. GET CURRENT DIFFICULTY
    # -----------------------------------------

    def get_difficulty(self):

        return self.difficulty

    # -----------------------------------------
    # 3. CHECK DIFFICULTY
    # -----------------------------------------

    def is_easy(self):

        return self.difficulty == "easy"

    def is_medium(self):

        return self.difficulty == "medium"

    def is_hard(self):

        return self.difficulty == "hard"

    # -----------------------------------------
    # 4. GET DIFFICULTY SETTINGS
    # -----------------------------------------

    def get_settings(self):

        settings = {

            "easy": {
                "strategy": "random",
                "memory": False,
                "adaptation": False
            },

            "medium": {
                "strategy": "pattern_based",
                "memory": True,
                "adaptation": False
            },

            "hard": {
                "strategy": "adaptive",
                "memory": True,
                "adaptation": True
            }

        }

        return settings[self.difficulty].copy()