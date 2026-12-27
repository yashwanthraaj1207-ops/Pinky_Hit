# =============================================
# PINKY HIT - GAME CONTROLLER
# Controls AI, Toss, Match and Gameplay
# =============================================

import random

from backend.game_logic.match_manager import MatchManager
from backend.ai_opponent.ai_player import AIPlayer
from backend.game_logic.game_logic import GameLogic


class GameController:

    # =============================================
    # INITIALIZATION
    # =============================================

    def __init__(
        self,
        difficulty="medium",
        total_overs=5,
        max_wickets=10
    ):

        self.total_overs = total_overs
        self.max_wickets = max_wickets

        self.match = MatchManager(
            human_team="Human",
            ai_team="AI",
            total_overs=total_overs,
            max_wickets=max_wickets
        )

        self.ai = AIPlayer(difficulty)

        self.game_logic = GameLogic()

        self.is_started = False

    # =============================================
    # 1. PERFORM TOSS
    # =============================================

    def perform_toss(self, human_move, toss_choice):

        if self.is_started:
            raise RuntimeError(
                "Match has already started."
            )

        if self.match.toss_result is not None:
            raise RuntimeError(
                "Toss has already been completed."
            )

        if (
            not isinstance(human_move, int)
            or isinstance(human_move, bool)
            or not 1 <= human_move <= 10
        ):

            raise ValueError(
                "Toss move must be between 1 and 10."
            )

        if toss_choice not in ("odd", "even"):

            raise ValueError(
                "Toss choice must be odd or even."
            )

        return self.match.perform_toss(
            human_move,
            toss_choice
        )

    # =============================================
    # 2. START MATCH
    # =============================================

    def start_match(self, toss_winner, decision):

        if self.is_started:

            raise RuntimeError(
                "Match has already started."
            )

        if toss_winner not in ("Human", "AI"):

            raise ValueError(
                "Invalid toss winner."
            )

        if decision not in ("bat", "bowl"):

            raise ValueError(
                "Decision must be bat or bowl."
            )

        result = self.match.start_match(
            toss_winner,
            decision
        )

        self.ai.reset()

        self.is_started = True

        return result

    # =============================================
    # 3. START MATCH AFTER TOSS
    # =============================================

    def start_match_after_toss(
        self,
        human_move,
        toss_choice,
        human_decision="bat"
    ):

        if human_decision not in ("bat", "bowl"):

            raise ValueError(
                "Decision must be bat or bowl."
            )

        # Perform toss.

        toss = self.perform_toss(
            human_move,
            toss_choice
        )

        # Determine decision.

        if toss["winner"] == "Human":

            decision = human_decision

        else:

            decision = random.choice(
                ["bat", "bowl"]
            )

        # Start match.

        match_result = self.start_match(
            toss["winner"],
            decision
        )

        return {
            "toss": toss,
            "match": match_result
        }

    # =============================================
    # 4. PROCESS HUMAN MOVE
    # =============================================

    def play_ball(self, human_move):

        if not self.is_started:

            raise RuntimeError(
                "Match has not started."
            )

        if self.match.is_match_completed:

            raise RuntimeError(
                "Match has already completed."
            )

        # Validate gesture.

        self.game_logic.validate_move(
            human_move
        )

        current_innings = self.match.current_innings

        batting_team = current_innings.batting_team

        # -----------------------------------------
        # HUMAN BATTING
        # -----------------------------------------

        if batting_team == "Human":

            ai_move = self.ai.bowl()

            result = self.match.process_ball(
                human_move,
                ai_move
            )

        # -----------------------------------------
        # AI BATTING
        # -----------------------------------------

        else:

            ai_move = self.ai.bat()

            result = self.match.process_ball(
                ai_move,
                human_move
            )

        # -----------------------------------------
        # AI LEARNING
        # -----------------------------------------

        self.ai.observe_human_move(
            human_move
        )

        return {

            "human_move": human_move,

            "ai_move": ai_move,

            "result": result,

            "match_summary": (
                self.match.get_match_summary()
            ),

            "ai_info": (
                self.ai.get_player_info()
            )

        }

    # =============================================
    # 5. CHANGE DIFFICULTY
    # =============================================

    def set_difficulty(self, difficulty):

        if self.is_started:

            raise RuntimeError(
                "Change difficulty before starting a match."
            )

        self.ai.set_difficulty(
            difficulty
        )

    # =============================================
    # 6. GET SCOREBOARD
    # =============================================

    def get_scoreboard(self):

        scoreboard = (
            self.match.score_manager.get_scoreboard()
        )

        if (
            self.match.current_innings is not None
            and not self.match.is_match_completed
        ):

            current = (
                self.match.current_innings.get_summary()
            )

            scoreboard[
                self.match.current_innings_number
            ] = {

                "team": current["batting_team"],

                "runs": current["total_runs"],

                "wickets": current["wickets"],

                "overs": current["overs"]

            }

        return scoreboard

    # =============================================
    # 7. GET MATCH STATUS
    # =============================================

    def get_match_status(self):

        if not self.is_started:

            return {
                "status": "NOT_STARTED"
            }

        is_completed = (
            self.match.is_match_completed
        )

        current = None

        if (
            not is_completed
            and self.match.current_innings is not None
        ):

            current = (
                self.match.current_innings.get_summary()
            )

        return {

            "status": (
                "COMPLETED"
                if is_completed
                else "IN_PROGRESS"
            ),

            "current_innings": (
                self.match.current_innings_number
            ),

            "batting_team": (
                current["batting_team"]
                if current else None
            ),

            "bowling_team": (
                current.get("bowling_team")
                if current else None
            ),

            "runs": (
                current["total_runs"]
                if current else None
            ),

            "wickets": (
                current["wickets"]
                if current else None
            ),

            "overs": (
                current["overs"]
                if current else None
            ),

            "balls_bowled": (
                self.match.current_innings.balls_bowled
                if current else None
            ),

            "target": (
                self.match.current_innings.target
                if current else None
            ),

            "winner": self.match.winner,

            "toss_result": self.match.toss_result

        }

    # =============================================
    # 8. GET MATCH SUMMARY
    # =============================================

    def get_match_summary(self):

        return self.match.get_match_summary()

    # =============================================
    # 9. RESET MATCH
    # =============================================

    def reset(self):

        self.match = MatchManager(
            human_team="Human",
            ai_team="AI",
            total_overs=self.total_overs,
            max_wickets=self.max_wickets
        )

        self.ai.reset()

        self.is_started = False
