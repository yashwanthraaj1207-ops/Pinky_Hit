from backend.game_logic.innings_manager import InningsManager
from backend.game_logic.score_manager import ScoreManager
import random


class MatchManager:

    def __init__(
        self,
        human_team="Human",
        ai_team="AI",
        total_overs=5,
        max_wickets=10
    ):

        self.human_team = human_team
        self.ai_team = ai_team

        self.total_overs = total_overs
        self.max_wickets = max_wickets

        self.score_manager = ScoreManager()

        self.current_innings = None
        self.current_innings_number = 0

        self.first_innings_team = None
        self.second_innings_team = None

        self.target = None

        self.is_match_completed = False
        self.winner = None

        self.toss_result = None

    # -----------------------------------------
    # 1. PERFORM ODD-EVEN TOSS
    # -----------------------------------------

    def perform_toss(self, human_move, toss_choice):

        if self.toss_result is not None or self.current_innings_number != 0:
            raise RuntimeError("Toss has already been completed.")

        if not isinstance(human_move, int) or isinstance(human_move, bool):
            raise ValueError("Human toss move must be an integer.")

        if human_move not in range(1, 11):
            raise ValueError("Invalid human toss move. Must be between 1 and 10.")

        if toss_choice not in ("odd", "even"):
            raise ValueError("Toss choice must be odd or even.")

        # AI independently generates its own toss move (never treated as human input).
        ai_move = random.randint(1, 10)

        # Calculate toss total exactly once.
        toss_total = human_move + ai_move

        # Determine odd/even result.
        result = "even" if toss_total % 2 == 0 else "odd"

        # Compare against human's selected odd/even choice.
        if result == toss_choice:
            toss_winner = self.human_team
        else:
            toss_winner = self.ai_team

        self.toss_result = {
            "human_move": human_move,
            "ai_move": ai_move,
            "total": toss_total,
            "result": result,
            "human_choice": toss_choice,
            "winner": toss_winner
        }

        return self.toss_result.copy()

    # -----------------------------------------
    # 2. START MATCH
    # -----------------------------------------

    def start_match(self, toss_winner, decision):

        if toss_winner not in (
            self.human_team,
            self.ai_team
        ):
            raise ValueError("Invalid toss winner.")

        if decision not in ("bat", "bowl"):
            raise ValueError("Decision must be bat or bowl.")

        if self.current_innings_number != 0:
            raise RuntimeError("Match has already started.")

        if toss_winner == self.human_team:

            batting_first = (
                self.human_team
                if decision == "bat"
                else self.ai_team
            )

        else:

            batting_first = (
                self.ai_team
                if decision == "bat"
                else self.human_team
            )

        self.first_innings_team = batting_first

        self.second_innings_team = (
            self.ai_team
            if batting_first == self.human_team
            else self.human_team
        )

        self.start_innings(
            batting_team=self.first_innings_team,
            bowling_team=self.second_innings_team
        )

        return {
            "toss_winner": toss_winner,
            "decision": decision,
            "batting_first": self.first_innings_team,
            "bowling_first": self.second_innings_team,
            "toss_result": self.toss_result
        }

    # -----------------------------------------
    # 3. START INNINGS
    # -----------------------------------------

    def start_innings(
        self,
        batting_team,
        bowling_team,
        target=None
    ):

        self.current_innings_number += 1

        self.current_innings = InningsManager(
            batting_team=batting_team,
            bowling_team=bowling_team,
            total_overs=self.total_overs,
            max_wickets=self.max_wickets,
            target=target
        )

    # -----------------------------------------
    # 4. PROCESS BALL
    # -----------------------------------------

    def process_ball(self, batter_move, bowler_move):

        if self.is_match_completed:
            raise RuntimeError("Match has completed.")

        if self.current_innings is None:
            raise RuntimeError("Match has not started.")

        result = self.current_innings.process_ball(
            batter_move,
            bowler_move
        )

        if self.current_innings.is_completed:
            self.complete_innings()

        return result

    # -----------------------------------------
    # 5. COMPLETE INNINGS
    # -----------------------------------------

    def complete_innings(self):

        summary = self.current_innings.get_summary()

        self.score_manager.record_innings(
            self.current_innings_number,
            summary
        )

        if self.current_innings_number == 1:

            self.target = summary["total_runs"] + 1

            self.start_innings(
                batting_team=self.second_innings_team,
                bowling_team=self.first_innings_team,
                target=self.target
            )

        else:

            self.finish_match()

    # -----------------------------------------
    # 6. FINISH MATCH
    # -----------------------------------------

    def finish_match(self):

        first_score = self.score_manager.get_total_runs(1)

        second_score = self.score_manager.get_total_runs(2)

        if second_score > first_score:
            self.winner = self.second_innings_team

        elif first_score > second_score:
            self.winner = self.first_innings_team

        else:
            self.winner = "TIE"

        self.is_match_completed = True

    # -----------------------------------------
    # 7. GET MATCH SUMMARY
    # -----------------------------------------

    def get_match_summary(self):

        return {
            "first_innings": self.score_manager.get_innings_score(1),
            "second_innings": self.score_manager.get_innings_score(2),
            "target": self.target,
            "winner": self.winner,
            "toss_result": self.toss_result,
            "is_match_completed": self.is_match_completed
        }