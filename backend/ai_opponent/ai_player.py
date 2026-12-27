from backend.ai_opponent.strategy_engine import StrategyEngine
from backend.ai_opponent.difficulty_manager import DifficultyManager


class AIPlayer:

    def __init__(self, difficulty="easy"):

        self.difficulty_manager = DifficultyManager(difficulty)

        self.strategy_engine = StrategyEngine(difficulty)

        self.name = "AI"

        self.is_active = True

    # -----------------------------------------
    # 1. SET DIFFICULTY
    # -----------------------------------------

    def set_difficulty(self, difficulty):

        self.difficulty_manager.set_difficulty(difficulty)

        self.strategy_engine.set_difficulty(difficulty)

    # -----------------------------------------
    # 2. GET DIFFICULTY
    # -----------------------------------------

    def get_difficulty(self):

        return self.difficulty_manager.get_difficulty()

    # -----------------------------------------
    # 3. GENERATE BATTING MOVE
    # -----------------------------------------

    def bat(self):

        if not self.is_active:
            raise RuntimeError("AI player is inactive.")

        return self.strategy_engine.generate_move(
            role="batting"
        )

    # -----------------------------------------
    # 4. GENERATE BOWLING MOVE
    # -----------------------------------------

    def bowl(self):

        if not self.is_active:
            raise RuntimeError("AI player is inactive.")

        return self.strategy_engine.generate_move(
            role="bowling"
        )

    # -----------------------------------------
    # 5. OBSERVE HUMAN MOVE
    # -----------------------------------------

    def observe_human_move(self, human_move):

        if not self.is_active:
            raise RuntimeError("AI player is inactive.")

        self.strategy_engine.observe_human_move(
            human_move
        )

    # -----------------------------------------
    # 6. RESET AI MEMORY
    # -----------------------------------------

    def reset(self):

        self.strategy_engine.reset_history()

        self.is_active = True

    # -----------------------------------------
    # 7. ACTIVATE / DEACTIVATE AI
    # -----------------------------------------

    def deactivate(self):

        self.is_active = False

    def activate(self):

        self.is_active = True

    # -----------------------------------------
    # 8. GET AI INFORMATION
    # -----------------------------------------

    def get_player_info(self):

        return {
            "name": self.name,
            "difficulty": self.get_difficulty(),
            "is_active": self.is_active,
            "observed_moves": len(
                self.strategy_engine.human_history
            )
        }