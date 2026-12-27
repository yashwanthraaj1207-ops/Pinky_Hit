import random
from collections import Counter

from backend.game_logic.game_logic import GameLogic
from backend.ai_opponent.difficulty_manager import DifficultyManager


class StrategyEngine:

    VALID_MOVES = list(range(1, 12))

    def __init__(self, difficulty="easy"):

        self.difficulty_manager = DifficultyManager(difficulty)

        self.human_history = []

        self.game_logic = GameLogic()

        self.max_history = 50

    # -----------------------------------------
    # 1. SET DIFFICULTY
    # -----------------------------------------

    def set_difficulty(self, difficulty):

        self.difficulty_manager.set_difficulty(difficulty)

    # -----------------------------------------
    # 2. RECORD HUMAN MOVE
    # -----------------------------------------

    def observe_human_move(self, move):

        if not GameLogic.is_valid_move(move):
            raise ValueError("Invalid human gesture.")

        self.human_history.append(move)

        if len(self.human_history) > self.max_history:

            self.human_history.pop(0)

    # -----------------------------------------
    # 3. PREDICT HUMAN MOVE
    # -----------------------------------------

    def predict_human_move(self):

        if not self.human_history:
            return random.choice(self.VALID_MOVES)

        difficulty = self.difficulty_manager.get_difficulty()

        # Medium: Most frequently used gesture.
        if difficulty == "medium":

            counts = Counter(self.human_history)

            highest_frequency = max(counts.values())

            candidates = [
                move
                for move, count in counts.items()
                if count == highest_frequency
            ]

            return random.choice(candidates)

        # Hard: Give more importance to recent gestures.
        if difficulty == "hard":

            scores = {
                move: 0
                for move in self.VALID_MOVES
            }

            for index, move in enumerate(self.human_history):

                weight = index + 1

                scores[move] += weight

            highest_score = max(scores.values())

            candidates = [
                move
                for move, score in scores.items()
                if score == highest_score
            ]

            return random.choice(candidates)

        # Easy: Random prediction.
        return random.choice(self.VALID_MOVES)

    # -----------------------------------------
    # 4. AI BATTING STRATEGY
    # -----------------------------------------

    def choose_batting_move(self, predicted_bowler_move):

        best_moves = []

        highest_runs = -1

        for ai_move in self.VALID_MOVES:

            result = self.game_logic.calculate_runs(
                ai_move,
                predicted_bowler_move
            )

            if result["is_out"]:
                continue

            runs = result["runs"]

            if runs > highest_runs:

                highest_runs = runs

                best_moves = [ai_move]

            elif runs == highest_runs:

                best_moves.append(ai_move)

        return random.choice(best_moves)

    # -----------------------------------------
    # 5. AI BOWLING STRATEGY
    # -----------------------------------------

    def choose_bowling_move(self, predicted_batter_move):

        # Try to match the predicted human gesture.
        return predicted_batter_move

    # -----------------------------------------
    # 6. GENERATE AI MOVE
    # -----------------------------------------

    def generate_move(self, role):

        if role not in ("batting", "bowling"):

            raise ValueError(
                "Role must be batting or bowling."
            )

        difficulty = self.difficulty_manager.get_difficulty()

        # Easy mode uses completely random moves.
        if difficulty == "easy":

            return random.choice(self.VALID_MOVES)

        predicted_move = self.predict_human_move()

        if role == "batting":

            return self.choose_batting_move(
                predicted_move
            )

        return self.choose_bowling_move(
            predicted_move
        )

    # -----------------------------------------
    # 7. RESET PLAYER HISTORY
    # -----------------------------------------

    def reset_history(self):

        self.human_history.clear()