import cv2

from ai_engine.camera.camera_manager import CameraManager
from ai_engine.vision.image_processor import ImageProcessor
from ai_engine.vision.hand_detector import HandDetector
from ai_engine.vision.landmark_extractor import LandmarkExtractor
from ai_engine.vision.feature_extractor import FeatureExtractor
from ai_engine.vision.gesture_stabilizer import GestureStabilizer
from ai_engine.vision.visualizer import Visualizer

from ai_engine.machine_learning.adaptive_trainer import AdaptiveModelTrainer
from ai_engine.machine_learning.calibration_manager import (
    DEFAULT_SAMPLES_PER_GESTURE,
    CalibrationManager,
)
from ai_engine.machine_learning.gesture_predictor import (
    DEFAULT_IMPUTER_PATH,
    DEFAULT_MODEL_PATH,
    DEFAULT_SCALER_PATH,
    GesturePredictor
)
from ai_engine.machine_learning.player_model_manager import PlayerModelManager


MODE_GAMEPLAY = "gameplay"
MODE_CALIBRATION = "calibration"
VALID_MODES = (MODE_GAMEPLAY, MODE_CALIBRATION)


class VisionPipeline:

    MODE_GAMEPLAY = MODE_GAMEPLAY
    MODE_CALIBRATION = MODE_CALIBRATION

    def __init__(
        self,
        model_path=DEFAULT_MODEL_PATH,
        scaler_path=DEFAULT_SCALER_PATH,
        imputer_path=DEFAULT_IMPUTER_PATH,
        gesture_predictor=None,
        player_id=None,
        mode=MODE_GAMEPLAY,
        player_model_manager=None,
        calibration_manager=None,
        trainer=None
    ):

        if mode not in VALID_MODES:
            raise ValueError(f"Invalid mode '{mode}'. Expected one of {VALID_MODES}.")

        # -------------------------------------
        # INITIALIZE COMPONENTS
        # -------------------------------------

        self.camera = CameraManager()
        self.image_processor = ImageProcessor()
        self.hand_detector = HandDetector()
        self.landmark_extractor = LandmarkExtractor()
        self.feature_extractor = FeatureExtractor()

        self.player_model_manager = (
            player_model_manager
            if player_model_manager is not None
            else PlayerModelManager()
        )
        self.calibration_manager = (
            calibration_manager
            if calibration_manager is not None
            else CalibrationManager(player_model_manager=self.player_model_manager)
        )
        self.trainer = (
            trainer
            if trainer is not None
            else AdaptiveModelTrainer(player_model_manager=self.player_model_manager)
        )

        self.mode = mode
        self.active_player_id = None
        self._default_model_path = model_path
        self._default_scaler_path = scaler_path
        self._default_imputer_path = imputer_path

        # -------------------------------------
        # INITIALIZE GESTURE PREDICTOR
        # -------------------------------------

        if gesture_predictor is not None:
            self.gesture_predictor = gesture_predictor
            self._owns_predictor = False
            self.active_player_id = getattr(gesture_predictor, "player_id", None)
            if not self.gesture_predictor.is_loaded():
                self.gesture_predictor.load_model()
        elif player_id is not None and self.player_model_manager.has_player_model(player_id):
            self.gesture_predictor = self.player_model_manager.create_predictor_for_player(
                player_id
            )
            self._owns_predictor = True
            self.active_player_id = self.gesture_predictor.player_id
        elif self.mode == MODE_GAMEPLAY:
            self.gesture_predictor = GesturePredictor(
                model_path=model_path,
                scaler_path=scaler_path,
                imputer_path=imputer_path
            )
            self._owns_predictor = True
            self.gesture_predictor.load_model()
        else:
            # Defer default model loading when initialized solely for calibration.
            self.gesture_predictor = None
            self._owns_predictor = False

        # -------------------------------------
        # INITIALIZE STABILIZER AND VISUALIZER
        # -------------------------------------

        self.gesture_stabilizer = GestureStabilizer()
        self.visualizer = Visualizer()

        # -------------------------------------
        # PIPELINE STATUS
        # -------------------------------------

        self.is_running = False
        self.hand_present = False
        self.last_raw_prediction = None
        self.last_confidence = None
        self.last_landmarks = None
        self.last_calibration_state = None

    # =========================================
    # MODE & PLAYER MODEL MANAGEMENT
    # =========================================

    def get_mode(self):
        return self.mode

    def set_mode(self, mode):
        if mode not in VALID_MODES:
            raise ValueError(f"Invalid mode '{mode}'. Expected one of {VALID_MODES}.")
        if mode == MODE_GAMEPLAY and self.gesture_predictor is None:
            self.use_default_model()
        self.mode = mode
        self.gesture_stabilizer.reset()
        self.last_raw_prediction = None
        self.last_confidence = None
        return self.mode

    def check_player_model(self, player_id):
        return self.player_model_manager.has_player_model(player_id)

    def get_player_model_info(self, player_id):
        return self.player_model_manager.get_player_info(player_id)

    def load_player_model(self, player_id):
        """Load a player's personalized model without mutating a shared predictor."""
        new_predictor = self.player_model_manager.create_predictor_for_player(player_id)
        if self._owns_predictor and self.gesture_predictor is not None:
            self.gesture_predictor.close()
        self.gesture_predictor = new_predictor
        self._owns_predictor = True
        self.active_player_id = new_predictor.player_id
        self.gesture_stabilizer.reset()
        return self.get_active_model_info()

    def use_default_model(self):
        """Switch back to the global default GesturePredictor."""
        default_predictor = GesturePredictor(
            model_path=self._default_model_path,
            scaler_path=self._default_scaler_path,
            imputer_path=self._default_imputer_path
        )
        default_predictor.load_model()
        if self._owns_predictor and self.gesture_predictor is not None:
            self.gesture_predictor.close()
        self.gesture_predictor = default_predictor
        self._owns_predictor = True
        self.active_player_id = None
        self.gesture_stabilizer.reset()
        return self.get_active_model_info()

    def get_active_model_info(self):
        if self.gesture_predictor is None:
            return {"type": "none", "player_id": self.active_player_id}
        if hasattr(self.gesture_predictor, "get_model_info"):
            return self.gesture_predictor.get_model_info()
        return {
            "type": "personalized" if self.active_player_id else "default",
            "player_id": self.active_player_id,
            "selected_model_name": type(
                getattr(self.gesture_predictor, "model", None)
            ).__name__,
        }

    # =========================================
    # CALIBRATION CONTROL
    # =========================================

    def start_calibration(
        self,
        player_id,
        player_name=None,
        calibration_mode="fresh",
        target_per_gesture=DEFAULT_SAMPLES_PER_GESTURE,
        target_gestures=None
    ):
        self.set_mode(MODE_CALIBRATION)
        state = self.calibration_manager.start(
            player_id=player_id,
            player_name=player_name,
            calibration_mode=calibration_mode,
            target_per_gesture=target_per_gesture,
            target_gestures=target_gestures
        )
        self.last_calibration_state = state
        return state

    def pause_calibration(self):
        state = self.calibration_manager.pause()
        self.last_calibration_state = state
        return state

    def resume_calibration(self):
        state = self.calibration_manager.resume()
        self.last_calibration_state = state
        return state

    def skip_calibration_transition(self):
        state = self.calibration_manager.skip_transition()
        self.last_calibration_state = state
        return state

    def retry_calibration_gesture(self):
        state = self.calibration_manager.retry_current_gesture()
        self.last_calibration_state = state
        return state

    def cancel_calibration(self):
        state = self.calibration_manager.cancel()
        self.last_calibration_state = state
        self.mode = MODE_GAMEPLAY
        self.gesture_stabilizer.reset()
        return state

    def stop_calibration(self):
        if self.calibration_manager.is_active():
            self.calibration_manager.cancel()
        self.mode = MODE_GAMEPLAY
        self.gesture_stabilizer.reset()

    def get_calibration_state(self):
        return self.calibration_manager.get_state()

    def train_player_model(
        self,
        player_id,
        dataset_path=None,
        player_name=None,
        progress_callback=None,
        candidate_names=None,
        min_samples_per_class=10,
        test_size=0.2,
        cv_folds=3,
        load_after_training=True
    ):
        result = self.trainer.train_and_select(
            player_id=player_id,
            dataset_path=dataset_path,
            player_name=player_name,
            progress_callback=progress_callback,
            candidate_names=candidate_names,
            min_samples_per_class=min_samples_per_class,
            test_size=test_size,
            cv_folds=cv_folds,
        )
        self.calibration_manager.mark_completed()
        self.last_calibration_state = self.calibration_manager.get_state()
        if load_after_training:
            self.load_player_model(player_id)
            self.mode = MODE_GAMEPLAY
        return result

    # =========================================
    # START CAMERA
    # =========================================

    def start(self):

        self.camera.start_camera()

        self.is_running = True

    # =========================================
    # SHARED HAND & 68-FEATURE EXTRACTION
    # =========================================

    def _extract_hand_features(self, frame):
        """Run ImageProcessor -> HandDetector -> LandmarkExtractor -> FeatureExtractor."""
        rgb_frame = self.image_processor.process_frame(frame)
        results = self.hand_detector.detect_hands(rgb_frame)
        landmarks = self.landmark_extractor.extract_landmarks(results)

        if landmarks is None:
            return results, None, None

        raw_hand = landmarks[0]
        self.last_landmarks = [
            [round(float(point[0]), 4), round(float(point[1]), 4)]
            for point in raw_hand
        ]

        normalized_landmarks = self.landmark_extractor.normalize_landmarks(
            landmarks
        )
        features = self.feature_extractor.get_feature_vector(
            normalized_landmarks[0]
        )
        return results, raw_hand, features

    # =========================================
    # INTERNAL FRAME ANALYSIS (GAMEPLAY MODE)
    # =========================================

    def _analyze_frame(self, frame):

        # Reset per-frame tracking state.
        self.hand_present = False
        self.last_raw_prediction = None
        self.last_confidence = None
        self.last_landmarks = None

        if frame is None:
            return None, None, None

        # Never run gameplay prediction or stabilizer updates during calibration.
        if self.mode == MODE_CALIBRATION:
            return None, None, None

        if self.gesture_predictor is None:
            self.use_default_model()

        # Shared MediaPipe + 21 landmarks + 68-feature extraction pipeline.
        results, raw_hand, features = self._extract_hand_features(frame)

        self.hand_present = raw_hand is not None

        prediction = None
        confidence = None

        # -------------------------------------
        # GESTURE RECOGNITION
        # -------------------------------------

        if features is not None:

            # Predict gesture.
            predicted_gesture, confidence = (
                self.gesture_predictor.predict_with_confidence(
                    features
                )
            )

            self.last_raw_prediction = predicted_gesture
            self.last_confidence = confidence

            # Stabilize gesture.
            confirmed_gesture = self.gesture_stabilizer.update(
                predicted_gesture,
                confidence
            )

            if confirmed_gesture is not None:
                prediction = confirmed_gesture

        else:

            # Reset stabilizer when hand disappears.
            self.gesture_stabilizer.reset()

        return prediction, confidence, results

    # =========================================
    # CALIBRATION FRAME ANALYSIS
    # =========================================

    def _draw_calibration_overlay(self, frame, state):
        h, w = frame.shape[:2]
        status_color = {
            "ok": (80, 220, 120),
            "warn": (60, 200, 255),
            "error": (80, 80, 255),
        }.get(state.get("guide_status"), (220, 210, 120))

        # Centered hand positioning guide box matching CalibrationManager bounds.
        x1, y1 = int(w * 0.14), int(h * 0.12)
        x2, y2 = int(w * 0.86), int(h * 0.88)
        cv2.rectangle(frame, (x1, y1), (x2, y2), status_color, 2)

        label = state.get("current_gesture_label") or "-"
        count = state.get("current_count", 0)
        target = state.get("target_per_gesture", DEFAULT_SAMPLES_PER_GESTURE)
        cv2.putText(
            frame,
            f"Calibrating Gesture {label}: {count}/{target}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            status_color,
            2
        )
        msg = state.get("guidance_message") or ""
        if msg:
            cv2.putText(
                frame,
                msg[:64],
                (20, 75),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )
        return frame

    def process_calibration_frame(self, frame, draw=False):
        """Process one frame in Calibration mode using the shared vision pipeline."""
        self.hand_present = False
        self.last_raw_prediction = None
        self.last_confidence = None
        self.last_landmarks = None

        if frame is None:
            return None, self.get_calibration_state()

        if self.mode != MODE_CALIBRATION:
            self.set_mode(MODE_CALIBRATION)

        results, raw_hand, features = self._extract_hand_features(frame)
        self.hand_present = raw_hand is not None

        _, state = self.calibration_manager.evaluate_and_collect(raw_hand, features)
        if state.get("landmarks") is None and self.last_landmarks is not None:
            state["landmarks"] = self.last_landmarks
            state["hand_present"] = True
        self.last_calibration_state = state

        if draw:
            frame = self.visualizer.draw_hand_landmarks(
                frame,
                self.hand_detector,
                results
            )
            frame = self._draw_calibration_overlay(frame, state)

        return frame, state

    # =========================================
    # PROCESS EXTERNAL IMAGE (BROWSER FRAME)
    # =========================================

    def process_image(self, frame, draw=False):

        if frame is None:
            self.hand_present = False
            self.last_raw_prediction = None
            self.last_confidence = None
            self.last_landmarks = None
            return None, None

        if self.mode == MODE_CALIBRATION:
            out_frame, _ = self.process_calibration_frame(frame, draw=draw)
            return out_frame, None

        prediction, confidence, results = self._analyze_frame(frame)

        if draw:
            frame = self.visualizer.draw_hand_landmarks(
                frame,
                self.hand_detector,
                results
            )
            frame = self.visualizer.display_prediction(
                frame,
                prediction,
                confidence
            )

        return frame, prediction

    def get_tracking_state(self):

        return {
            "mode": self.mode,
            "hand_present": self.hand_present,
            "raw_prediction": self.last_raw_prediction,
            "confidence": (
                round(float(self.last_confidence), 3)
                if self.last_confidence is not None
                else None
            ),
            "stable_frames": len(self.gesture_stabilizer.prediction_history),
            "required_frames": self.gesture_stabilizer.required_frames,
            "landmarks": self.last_landmarks,
            "model_info": self.get_active_model_info(),
        }

    # =========================================
    # PROCESS CAMERA FRAME
    # =========================================

    def process_frame(self):

        frame = self.camera.get_frame()

        if frame is None:
            self.hand_present = False
            self.last_raw_prediction = None
            self.last_confidence = None
            self.last_landmarks = None
            return None, None

        if self.mode == MODE_CALIBRATION:
            cal_frame, _ = self.process_calibration_frame(frame, draw=True)
            return cal_frame, None

        prediction, confidence, results = self._analyze_frame(frame)

        # -------------------------------------
        # VISUALIZATION
        # -------------------------------------

        frame = self.visualizer.draw_hand_landmarks(
            frame,
            self.hand_detector,
            results
        )

        frame = self.visualizer.display_prediction(
            frame,
            prediction,
            confidence
        )

        return frame, prediction

    # =========================================
    # RUN CALIBRATION (LOCAL WEBCAM)
    # =========================================

    def run_calibration(
        self,
        player_id,
        player_name=None,
        calibration_mode="fresh",
        target_per_gesture=DEFAULT_SAMPLES_PER_GESTURE,
        target_gestures=None,
        progress_callback=None
    ):
        self.start_calibration(
            player_id=player_id,
            player_name=player_name,
            calibration_mode=calibration_mode,
            target_per_gesture=target_per_gesture,
            target_gestures=target_gestures,
        )
        self.start()
        try:
            while self.is_running:
                frame = self.camera.get_frame()
                if frame is None:
                    continue
                drawn, state = self.process_calibration_frame(frame, draw=True)
                self.visualizer.show_frame("Hand Cricket AI - Calibration", drawn)
                if state.get("ready_to_train"):
                    return self.train_player_model(
                        player_id=player_id,
                        player_name=player_name,
                        progress_callback=progress_callback,
                    )
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    self.cancel_calibration()
                    return None
        finally:
            self.camera.stop_camera()
            self.is_running = False
            try:
                cv2.destroyAllWindows()
            except cv2.error:
                pass

    # =========================================
    # RUN PIPELINE
    # =========================================

    def run(self):

        self.start()

        try:

            while self.is_running:

                frame, prediction = self.process_frame()

                if frame is None:
                    continue

                self.visualizer.show_frame(
                    "Hand Cricket AI",
                    frame
                )

                # Press Q to exit.
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

        finally:

            self.close()

    # =========================================
    # CLOSE PIPELINE
    # =========================================

    def close(self):

        self.is_running = False

        self.camera.stop_camera()

        self.hand_detector.close()

        if self._owns_predictor and self.gesture_predictor is not None:
            self.gesture_predictor.close()

        self.gesture_stabilizer.close()

        self.visualizer.close()

        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


# =============================================
# MAIN EXECUTION
# =============================================

if __name__ == "__main__":

    pipeline = VisionPipeline()

    pipeline.run()