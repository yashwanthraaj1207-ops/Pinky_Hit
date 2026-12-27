from backend.ai_opponent.strategy_engine import StrategyEngine
from backend.ai_opponent.difficulty_manager import DifficultyManager


class AIPlayer:
    """Public AI facade. Existing frontend-facing methods are preserved."""

    def __init__(self, difficulty="easy"):
        self.difficulty_manager = DifficultyManager(difficulty)
        self.strategy_engine = StrategyEngine(difficulty)
        self.name = "AI"
        self.is_active = True

    # Keep the existing public API and method signatures unchanged.
    def set_difficulty(self, difficulty):
        # Validate first, then update both managers to keep them in sync.
        self.difficulty_manager.set_difficulty(difficulty)
        self.strategy_engine.set_difficulty(difficulty)

    def get_difficulty(self):
        return self.difficulty_manager.get_difficulty()

    def bat(self):
        if not self.is_active:
            raise RuntimeError("AI player is inactive.")
        return self.strategy_engine.generate_move(role="batting")

    def bowl(self):
        if not self.is_active:
            raise RuntimeError("AI player is inactive.")
        return self.strategy_engine.generate_move(role="bowling")

    def observe_human_move(self, human_move):
        if not self.is_active:
            raise RuntimeError("AI player is inactive.")
        self.strategy_engine.observe_human_move(human_move)

    def reset(self):
        self.strategy_engine.reset_history()
        self.is_active = True

    def deactivate(self):
        self.is_active = False

    def activate(self):
        self.is_active = True

    def get_player_info(self):
        # Preserve the original dictionary shape for frontend compatibility.
        return {
            "name": self.name,
            "difficulty": self.get_difficulty(),
            "is_active": self.is_active,
            "observed_moves": len(self.strategy_engine.human_history),
        }
