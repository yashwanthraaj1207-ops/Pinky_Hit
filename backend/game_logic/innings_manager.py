from backend.game_logic.game_logic import GameLogic


class InningsManager:

    def __init__(
        self,
        batting_team,
        bowling_team,
        total_overs=5,
        max_wickets=10,
        target=None
    ):

        self.batting_team = batting_team
        self.bowling_team = bowling_team

        self.total_overs = total_overs
        self.max_wickets = max_wickets
        self.target = target

        self.total_runs = 0
        self.wickets = 0

        self.balls_bowled = 0

        self.is_completed = False

        self.game_logic = GameLogic()

    # -----------------------------------------
    # 1. CALCULATE CURRENT OVERS
    # -----------------------------------------

    def get_overs(self):

        completed_overs = self.balls_bowled // 6
        remaining_balls = self.balls_bowled % 6

        return f"{completed_overs}.{remaining_balls}"

    # -----------------------------------------
    # 2. PROCESS ONE BALL
    # -----------------------------------------

    def process_ball(self, batter_move, bowler_move):

        if self.is_completed:
            raise RuntimeError("Innings has already completed.")

        result = self.game_logic.calculate_runs(
            batter_move,
            bowler_move
        )

        self.balls_bowled += 1

        if result["is_out"]:

            self.wickets += 1

        else:

            self.total_runs += result["runs"]

        self.check_innings_completion()

        return {
            "batting_team": self.batting_team,
            "bowling_team": self.bowling_team,
            "batter_move": batter_move,
            "bowler_move": bowler_move,
            "runs_scored": result["runs"],
            "is_out": result["is_out"],
            "total_runs": self.total_runs,
            "wickets": self.wickets,
            "overs": self.get_overs(),
            "is_completed": self.is_completed
        }

    # -----------------------------------------
    # 3. CHECK INNINGS COMPLETION
    # -----------------------------------------

    def check_innings_completion(self):

        max_balls = self.total_overs * 6

        if self.wickets >= self.max_wickets:

            self.is_completed = True

        elif self.balls_bowled >= max_balls:

            self.is_completed = True

        elif (
            self.target is not None
            and self.total_runs >= self.target
        ):

            self.is_completed = True

        return self.is_completed

    # -----------------------------------------
    # 4. GET INNINGS SUMMARY
    # -----------------------------------------

    def get_summary(self):

        return {
            "batting_team": self.batting_team,
            "bowling_team": self.bowling_team,
            "total_runs": self.total_runs,
            "wickets": self.wickets,
            "overs": self.get_overs(),
            "total_balls": self.balls_bowled,
            "target": self.target,
            "is_completed": self.is_completed
        }