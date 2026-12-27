class ScoreManager:

    def __init__(self):

        self.innings_scores = {}

    # -----------------------------------------
    # 1. RECORD INNINGS SCORE
    # -----------------------------------------

    def record_innings(self, innings_number, summary):

        if innings_number not in (1, 2):
            raise ValueError("Invalid innings number.")

        self.innings_scores[innings_number] = summary.copy()

    # -----------------------------------------
    # 2. GET INNINGS SCORE
    # -----------------------------------------

    def get_innings_score(self, innings_number):

        return self.innings_scores.get(innings_number)

    # -----------------------------------------
    # 3. GET TOTAL RUNS
    # -----------------------------------------

    def get_total_runs(self, innings_number):

        summary = self.get_innings_score(innings_number)

        if summary is None:
            return 0

        return summary["total_runs"]

    # -----------------------------------------
    # 4. GET WICKETS
    # -----------------------------------------

    def get_wickets(self, innings_number):

        summary = self.get_innings_score(innings_number)

        if summary is None:
            return 0

        return summary["wickets"]

    # -----------------------------------------
    # 5. GET SCOREBOARD
    # -----------------------------------------

    def get_scoreboard(self):

        scoreboard = {}

        for innings_number, summary in self.innings_scores.items():

            scoreboard[innings_number] = {
                "team": summary["batting_team"],
                "runs": summary["total_runs"],
                "wickets": summary["wickets"],
                "overs": summary["overs"]
            }

        return scoreboard

    # -----------------------------------------
    # 6. DISPLAY SCOREBOARD
    # -----------------------------------------

    def display_scoreboard(self):

        print("\n========== MATCH SCOREBOARD ==========\n")

        for innings_number in sorted(self.innings_scores):

            summary = self.innings_scores[innings_number]

            print(f"Innings {innings_number}")
            print(f"Team   : {summary['batting_team']}")
            print(
                f"Score  : {summary['total_runs']}/"
                f"{summary['wickets']}"
            )
            print(f"Overs  : {summary['overs']}")
            print("--------------------------------------")

        print("\n======================================\n")