import random
from collections import Counter, defaultdict

from backend.game_logic.game_logic import GameLogic
from backend.ai_opponent.difficulty_manager import DifficultyManager


class StrategyEngine:
    """Adaptive hand-cricket strategy engine with a backward-compatible API.

    The engine only learns from moves explicitly passed to observe_human_move().
    It never sees or assumes the player's next/future move.
    """

    VALID_MOVES = list(range(1, 12))
    SMOOTHING = 0.5
    OUT_VALUE = 8.0

    def __init__(self, difficulty="easy"):
        self.difficulty_manager = DifficultyManager(difficulty)
        self.human_history = []
        self.game_logic = GameLogic()
        self.max_history = 200

    def set_difficulty(self, difficulty):
        self.difficulty_manager.set_difficulty(difficulty)

    def observe_human_move(self, move):
        if not GameLogic.is_valid_move(move):
            raise ValueError("Invalid human gesture.")

        self.human_history.append(move)
        if len(self.human_history) > self.max_history:
            self.human_history.pop(0)

    # ------------------------- Prediction -------------------------

    @staticmethod
    def _normalise(scores):
        total = sum(max(0.0, value) for value in scores.values())
        if total <= 0:
            uniform = 1.0 / len(StrategyEngine.VALID_MOVES)
            return {move: uniform for move in StrategyEngine.VALID_MOVES}
        return {
            move: max(0.0, scores.get(move, 0.0)) / total
            for move in StrategyEngine.VALID_MOVES
        }

    def _frequency_distribution(self, moves, decay=1.0):
        scores = {move: self.SMOOTHING for move in self.VALID_MOVES}
        for index, observed in enumerate(moves):
            # Later observations receive greater weight when decay < 1.
            age = len(moves) - 1 - index
            scores[observed] += decay ** age
        return self._normalise(scores)

    def _sequence_distribution(self):
        """Estimate the next move from the most recent matching 1-3 move context."""
        history = self.human_history
        if len(history) < 2:
            return None, 0

        # Prefer longer contexts, but fall back to shorter contexts when there
        # are too few matching examples. This limits overfitting to rare patterns.
        for context_size in (3, 2, 1):
            if len(history) <= context_size:
                continue
            context = tuple(history[-context_size:])
            scores = {move: self.SMOOTHING for move in self.VALID_MOVES}
            matches = 0

            for index in range(context_size, len(history)):
                if tuple(history[index - context_size:index]) == context:
                    next_move = history[index]
                    recency_weight = 0.92 ** (len(history) - 1 - index)
                    scores[next_move] += recency_weight
                    matches += 1

            if matches:
                return self._normalise(scores), matches

        return None, 0

    def _predict_move_probabilities(self):
        """Return probabilities for every legal human move."""
        difficulty = self.difficulty_manager.get_difficulty()
        if difficulty == "easy" or not self.human_history:
            return self._normalise({move: 1.0 for move in self.VALID_MOVES})

        settings = self.difficulty_manager.get_settings()
        history = self.human_history
        global_dist = self._frequency_distribution(history, decay=1.0)
        recent_dist = self._frequency_distribution(
            history[-20:], decay=settings["recency_decay"]
        )

        if difficulty == "medium":
            # Medium recognises habits without aggressively exploiting them.
            combined = {
                move: 0.55 * global_dist[move] + 0.45 * recent_dist[move]
                for move in self.VALID_MOVES
            }
        else:
            # Hard combines long-term habits, recent form and learned sequences.
            sequence_dist, matches = self._sequence_distribution()
            if sequence_dist is None:
                sequence_weight = 0.0
            else:
                sequence_weight = min(0.58, 0.18 + 0.10 * matches)

            combined = {}
            for move in self.VALID_MOVES:
                base = 0.30 * global_dist[move] + 0.70 * recent_dist[move]
                if sequence_dist is not None:
                    base = (1.0 - sequence_weight) * base + sequence_weight * sequence_dist[move]
                combined[move] = base

        # A small probability floor keeps the AI uncertain: a human can change
        # strategy at any time, so historical patterns must never be treated as fact.
        floor = settings["randomness"] / len(self.VALID_MOVES)
        combined = {
            move: (1.0 - settings["randomness"]) * combined[move] + floor
            for move in self.VALID_MOVES
        }
        return self._normalise(combined)

    def predict_human_move(self):
        """Return the most likely move, retaining the original integer return type."""
        probabilities = self._predict_move_probabilities()
        highest = max(probabilities.values())
        candidates = [
            move for move, probability in probabilities.items()
            if abs(probability - highest) < 1e-12
        ]
        return random.choice(candidates)

    # ------------------------- Batting -------------------------

    def choose_batting_move(self, predicted_bowler_move):
        """Original single-prediction interface, retained for compatibility."""
        best_moves = []
        highest_runs = -1

        for ai_move in self.VALID_MOVES:
            result = self.game_logic.calculate_runs(ai_move, predicted_bowler_move)
            if result["is_out"]:
                continue
            runs = result["runs"]
            if runs > highest_runs:
                highest_runs = runs
                best_moves = [ai_move]
            elif runs == highest_runs:
                best_moves.append(ai_move)

        return random.choice(best_moves) if best_moves else random.choice(self.VALID_MOVES)

    def _choose_batting_move_probabilistic(self, opponent_probabilities):
        settings = self.difficulty_manager.get_settings()
        utilities = {}

        for ai_move in self.VALID_MOVES:
            expected_utility = 0.0
            for opponent_move, probability in opponent_probabilities.items():
                result = self.game_logic.calculate_runs(ai_move, opponent_move)
                if result["is_out"]:
                    outcome_utility = -self.OUT_VALUE * settings["risk_tolerance"]
                else:
                    outcome_utility = float(result["runs"])
                expected_utility += probability * outcome_utility
            utilities[ai_move] = expected_utility

        best_value = max(utilities.values())
        # Randomly choose among near-equal moves to avoid a mechanically
        # repetitive AI that a human could exploit.
        candidates = [
            move for move, value in utilities.items()
            if best_value - value <= 0.08
        ]
        return random.choice(candidates)

    # ------------------------- Bowling -------------------------

    def choose_bowling_move(self, predicted_batter_move):
        """Original single-prediction interface, retained for compatibility."""
        return predicted_batter_move

    def _choose_bowling_move_probabilistic(self, batter_probabilities):
        settings = self.difficulty_manager.get_settings()
        utilities = {}

        for ai_bowl_move in self.VALID_MOVES:
            expected_utility = 0.0
            for batter_move, probability in batter_probabilities.items():
                # calculate_runs expects (batter_move, bowler_move), matching
                # the argument order already used by the original batting code.
                result = self.game_logic.calculate_runs(batter_move, ai_bowl_move)
                if result["is_out"]:
                    outcome_utility = self.OUT_VALUE
                else:
                    outcome_utility = -float(result["runs"]) * settings["risk_tolerance"]
                expected_utility += probability * outcome_utility
            utilities[ai_bowl_move] = expected_utility

        best_value = max(utilities.values())
        candidates = [
            move for move, value in utilities.items()
            if best_value - value <= 0.08
        ]
        return random.choice(candidates)

    # ------------------------- Main decision API -------------------------

    def generate_move(self, role):
        if role not in ("batting", "bowling"):
            raise ValueError("Role must be batting or bowling.")

        difficulty = self.difficulty_manager.get_difficulty()

        if difficulty == "easy":
            return random.choice(self.VALID_MOVES)

        if difficulty == "medium":
            predicted_move = self.predict_human_move()
            if role == "batting":
                return self.choose_batting_move(predicted_move)
            return self.choose_bowling_move(predicted_move)

        # Hard evaluates all plausible opponent moves, not just one guessed move.
        probabilities = self._predict_move_probabilities()
        if role == "batting":
            return self._choose_batting_move_probabilistic(probabilities)
        return self._choose_bowling_move_probabilistic(probabilities)

    def reset_history(self):
        self.human_history.clear()
