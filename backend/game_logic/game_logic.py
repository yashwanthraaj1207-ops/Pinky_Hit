class GameLogic:

    VALID_MOVES = list(range(1, 12))

    # -----------------------------------------
    # 1. VALIDATE PLAYER MOVES
    # -----------------------------------------

    @staticmethod
    def validate_move(move):

        if not isinstance(move, int) or isinstance(move, bool):
            raise ValueError("Move must be an integer.")

        if move not in GameLogic.VALID_MOVES:
            raise ValueError(
                "Invalid gesture! Enter a value between 1 and 11."
            )

        return True

    # -----------------------------------------
    # 2. CALCULATE RUNS AND WICKETS
    # -----------------------------------------

    @staticmethod
    def calculate_runs(batter_move, bowler_move):

        GameLogic.validate_move(batter_move)
        GameLogic.validate_move(bowler_move)

        # Same gestures mean OUT.
        if batter_move == bowler_move:

            return {
                "runs": 0,
                "is_out": True,
                "result": "OUT"
            }

        # Dot gesture (11).
        if batter_move == 11:

            runs = bowler_move

        else:

            runs = batter_move

        return {
            "runs": runs,
            "is_out": False,
            "result": "RUNS"
        }

    # -----------------------------------------
    # 3. GET GAME RESULT
    # -----------------------------------------

    @staticmethod
    def get_result(batter_move, bowler_move):

        result = GameLogic.calculate_runs(
            batter_move,
            bowler_move
        )

        if result["is_out"]:
            return "BATTER OUT"

        return f"{result['runs']} RUNS"

    # -----------------------------------------
    # 4. CHECK VALID GESTURE
    # -----------------------------------------

    @staticmethod
    def is_valid_move(move):

        return (
            isinstance(move, int)
            and not isinstance(move, bool)
            and move in GameLogic.VALID_MOVES
        )