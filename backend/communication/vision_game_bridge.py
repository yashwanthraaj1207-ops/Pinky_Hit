# =============================================
# PINKY HIT - VISION GAME BRIDGE
# Connects Vision Pipeline and Game Controller
# =============================================

from ai_engine.vision.vision_pipeline import VisionPipeline
from communication.game_controller import GameController


class VisionGameBridge:

    # =============================================
    # INITIALIZATION
    # =============================================

    def __init__(
        self,
        difficulty="medium",
        total_overs=5,
        max_wickets=10,
        use_local_camera=True,
        gesture_predictor=None,
        player_id=None,
        player_model_manager=None
    ):

        if gesture_predictor is not None:
            self.vision = VisionPipeline(
                gesture_predictor=gesture_predictor
            )
        elif player_id is not None:
            self.vision = VisionPipeline(
                player_id=player_id,
                player_model_manager=player_model_manager
            )
        else:
            self.vision = VisionPipeline()

        self.player_id = player_id

        self.game = GameController(
            difficulty=difficulty,
            total_overs=total_overs,
            max_wickets=max_wickets
        )

        self.game_controller = self.game
        self.use_local_camera = bool(use_local_camera)

        self.is_running = False
        self.phase = "NOT_STARTED"

        self.toss_choice = None
        self.human_decision = None

        self.toss_result = None
        self.match_result = None

        self.awaiting_release = False

    # =============================================
    # START GAME
    # =============================================

    def start_game(
        self,
        toss_choice="even",
        decision="bat"
    ):

        if self.is_running:
            raise RuntimeError("Game is already running.")

        if toss_choice not in ("odd", "even"):
            raise ValueError("Toss choice must be odd or even.")

        if decision not in ("bat", "bowl"):
            raise ValueError("Decision must be bat or bowl.")

        self.toss_choice = toss_choice
        self.human_decision = decision

        self.toss_result = None
        self.match_result = None

        self.phase = "TOSS"
        self.awaiting_release = False

        if self.use_local_camera:
            try:
                self.vision.start()
                self.is_running = True
            except Exception:
                self.is_running = False
                self.phase = "STOPPED"
                self.awaiting_release = False
                try:
                    self.vision.close()
                except Exception as cleanup_error:
                    print("Vision cleanup error:", cleanup_error)
                raise
        else:
            # Remote/browser camera mode: never call cv2.VideoCapture(0).
            stabilizer = getattr(self.vision, "gesture_stabilizer", None)
            if stabilizer is not None and hasattr(stabilizer, "reset"):
                stabilizer.reset()
            self.is_running = True

        response = {
            "status": "TOSS_STARTED",
            "toss_choice": self.toss_choice,
            "human_decision": self.human_decision,
            "camera_mode": "local" if self.use_local_camera else "remote"
        }
        if hasattr(self.vision, "get_active_model_info"):
            model_info = self.vision.get_active_model_info()
            if isinstance(model_info, dict):
                response["model_info"] = model_info
        return response

    # =============================================
    # INTERNAL STATE TRANSITION FROM PREDICTION
    # =============================================

    def _handle_vision_result(self, prediction):

        if self.phase == "COMPLETED":
            return None

        # -----------------------------------------
        # HAND RELEASE DETECTION
        # -----------------------------------------

        if not self.vision.hand_present:
            self.awaiting_release = False
            return None

        if self.awaiting_release:
            return None

        if prediction is None:
            return None

        # =========================================
        # TOSS PHASE
        # =========================================

        if self.phase == "TOSS":

            # Prevent duplicate toss execution within the same match session.
            if self.toss_result is not None:
                self.phase = "MATCH"
                return None

            human_move = prediction

            if (
                not isinstance(human_move, int)
                or isinstance(human_move, bool)
                or not 1 <= human_move <= 10
            ):
                self.awaiting_release = True
                return {
                    "type": "INVALID_TOSS_MOVE",
                    "message": (
                        "Show a gesture between 1 and 10 "
                        "for the toss."
                    )
                }

            self.awaiting_release = True

            result = self.game.start_match_after_toss(
                human_move=human_move,
                toss_choice=self.toss_choice,
                human_decision=self.human_decision
            )

            self.toss_result = result.get("toss")
            self.match_result = result.get("match")
            self.phase = "MATCH"

            # Clear stabilized toss gesture so it cannot bleed into the first delivery.
            stabilizer = getattr(self.vision, "gesture_stabilizer", None)
            if stabilizer is not None and hasattr(stabilizer, "reset"):
                stabilizer.reset()

            return {
                "type": "TOSS_COMPLETED",
                "toss": self.toss_result,
                "match": self.match_result,
                "status": "MATCH_STARTED"
            }

        # =========================================
        # MATCH PHASE
        # =========================================

        if self.phase == "MATCH":

            human_move = prediction
            self.awaiting_release = True

            result = self.game.play_ball(human_move)
            match_status = self.game.get_match_status()

            if match_status.get("status") == "COMPLETED":
                self.phase = "COMPLETED"
                event_type = "MATCH_COMPLETED"
            else:
                event_type = "BALL_COMPLETED"

            # -------------------------------------
            # FLATTEN BALL RESULT
            # -------------------------------------

            ball_result = result.get("result", {})

            return {
                "type": event_type,
                "human_move": result.get("human_move"),
                "ai_move": result.get("ai_move"),
                "runs_scored": ball_result.get("runs_scored", 0),
                "is_out": ball_result.get("is_out", False),
                "total_runs": ball_result.get("total_runs", 0),
                "wickets": ball_result.get("wickets", 0),
                "overs": ball_result.get("overs", "0.0"),
                "is_completed": self.phase == "COMPLETED",
                "match_summary": result.get("match_summary"),
                "ai_info": result.get("ai_info")
            }

        return None

    # =============================================
    # PROCESS LOCAL CAMERA FRAME
    # =============================================

    def process_game_frame(self):

        if not self.is_running:
            return None, None

        frame, prediction = self.vision.process_frame()

        if frame is None:
            return None, None

        event = self._handle_vision_result(prediction)
        return frame, event

    # =============================================
    # PROCESS BROWSER-SUPPLIED FRAME (REMOTE MODE)
    # =============================================

    def process_external_frame(self, frame):

        if not self.is_running or frame is None:
            return None, None

        _, prediction = self.vision.process_image(frame, draw=False)
        event = self._handle_vision_result(prediction)

        if hasattr(self.vision, "get_tracking_state"):
            tracking = dict(self.vision.get_tracking_state())
        else:
            tracking = {
                "hand_present": bool(getattr(self.vision, "hand_present", False)),
                "raw_prediction": None,
                "confidence": None,
                "stable_frames": 0,
                "required_frames": 3,
                "landmarks": None
            }

        tracking["confirmed_gesture"] = prediction
        tracking["awaiting_release"] = self.awaiting_release
        tracking["phase"] = self.phase

        return event, tracking

    # =============================================
    # GET GAME STATUS
    # =============================================

    def get_game_status(self):

        return {
            "phase": self.phase,
            "toss_result": self.toss_result,
            "match_status": self.game.get_match_status()
        }

    # =============================================
    # GET SCOREBOARD
    # =============================================

    def get_scoreboard(self):

        if self.phase not in ("MATCH", "COMPLETED"):
            return {}

        return self.game.get_scoreboard()

    # =============================================
    # CLOSE GAME
    # =============================================

    def close(self):

        self.is_running = False
        self.phase = "STOPPED"
        self.awaiting_release = False

        try:
            self.vision.close()
        except Exception as error:
            print("Vision shutdown error:", error)
