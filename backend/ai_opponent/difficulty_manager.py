class DifficultyManager:
    """Central configuration for the three supported AI difficulty levels."""

    DIFFICULTIES = ("easy", "medium", "hard")

    # Keep the original setting keys (strategy, memory, adaptation) so existing
    # code that reads get_settings() remains compatible. Additional values are
    # consumed internally by StrategyEngine.
    SETTINGS = {
        "easy": {
            "strategy": "random",
            "memory": False,
            "adaptation": False,
            "prediction_strength": 0.0,
            "recency_decay": 1.0,
            "sequence_analysis": True,
            "risk_tolerance": 1.0,
            "randomness": 1.0,
            
        },
        "medium": {
            "strategy": "pattern_based",
            "memory": True,
            "adaptation": True,
            "prediction_strength": 0.65,
            "recency_decay": 0.90,
            "sequence_analysis": True,
            "risk_tolerance": 0.90,
            "randomness": 0.12,
        },
        "hard": {
            "strategy": "adaptive_probability",
            "memory": True,
            "adaptation": True,
            "prediction_strength": 1.0,
            "recency_decay": 0.94,
            "sequence_analysis": True,
            "risk_tolerance": 1.25,
            "randomness": 0.035,
        },
    }

    def __init__(self, difficulty="easy"):
        self.set_difficulty(difficulty)

    def set_difficulty(self, difficulty):
        if not isinstance(difficulty, str):
            raise ValueError("Invalid difficulty! Choose easy, medium or hard.")

        difficulty = difficulty.strip().lower()
        if difficulty not in self.DIFFICULTIES:
            raise ValueError("Invalid difficulty! Choose easy, medium or hard.")

        self.difficulty = difficulty

    def get_difficulty(self):
        return self.difficulty

    def is_easy(self):
        return self.difficulty == "easy"

    def is_medium(self):
        return self.difficulty == "medium"

    def is_hard(self):
        return self.difficulty == "hard"

    def get_settings(self):
        """Return a copy so callers cannot mutate the shared configuration."""
        return self.SETTINGS[self.difficulty].copy()
