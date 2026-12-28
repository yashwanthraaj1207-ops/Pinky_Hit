import cv2

from backend.ai_engine.camera.camera_manager import CameraManager
from backend.ai_engine.vision.image_processor import ImageProcessor
from backend.ai_engine.vision.hand_detector import HandDetector
from backend.ai_engine.vision.landmark_extractor import LandmarkExtractor
from backend.ai_engine.vision.feature_extractor import FeatureExtractor
from backend.ai_engine.vision.gesture_stabilizer import GestureStabilizer
from backend.ai_engine.vision.visualizer import Visualizer

from backend.ai_engine.machine_learning.gesture_predictor import (
    DEFAULT_IMPUTER_PATH,
    DEFAULT_MODEL_PATH,
    DEFAULT_SCALER_PATH,
    GesturePredictor
)


class VisionPipeline:

    def __init__(
        self,
        model_path=DEFAULT_MODEL_PATH,
        scaler_path=DEFAULT_SCALER_PATH,
        imputer_path=DEFAULT_IMPUTER_PATH,
        gesture_predictor=None
    ):

        # -------------------------------------
        # INITIALIZE COMPONENTS
        # -------------------------------------

        self.camera = CameraManager()
        self.image_processor = ImageProcessor()
        self.hand_detector = HandDetector()
        self.landmark_extractor = LandmarkExtractor()
        self.feature_extractor = FeatureExtractor()

        # -------------------------------------
        # INITIALIZE GESTURE PREDICTOR
        # -------------------------------------

        if gesture_predictor is not None:
            self.gesture_predictor = gesture_predictor
            self._owns_predictor = False
            if not self.gesture_predictor.is_loaded():
                self.gesture_predictor.load_model()
        else:
            self.gesture_predictor = GesturePredictor(
                model_path=model_path,
                scaler_path=scaler_path,
                imputer_path=imputer_path
            )
            self._owns_predictor = True
            self.gesture_predictor.load_model()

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

    # =========================================
    # START CAMERA
    # =========================================

    def start(self):

        self.camera.start_camera()

        self.is_running = True

    # =========================================
    # INTERNAL FRAME ANALYSIS
    # =========================================

    def _analyze_frame(self, frame):

        # Reset per-frame tracking state.
        self.hand_present = False
        self.last_raw_prediction = None
        self.last_confidence = None
        self.last_landmarks = None

        if frame is None:
            return None, None, None

        # -------------------------------------
        # IMAGE PROCESSING
        # -------------------------------------

        rgb_frame = self.image_processor.process_frame(frame)

        # -------------------------------------
        # HAND DETECTION
        # -------------------------------------

        results = self.hand_detector.detect_hands(rgb_frame)

        # -------------------------------------
        # LANDMARK EXTRACTION
        # -------------------------------------

        landmarks = self.landmark_extractor.extract_landmarks(results)

        self.hand_present = landmarks is not None

        prediction = None
        confidence = None

        # -------------------------------------
        # GESTURE RECOGNITION
        # -------------------------------------

        if landmarks is not None:

            # Save 2D normalized image coordinates for frontend overlay.
            self.last_landmarks = [
                [round(float(point[0]), 4), round(float(point[1]), 4)]
                for point in landmarks[0]
            ]

            normalized_landmarks = (
                self.landmark_extractor.normalize_landmarks(
                    landmarks
                )
            )

            for hand in normalized_landmarks:

                # Extract features (exact 68-feature ML format).
                features = self.feature_extractor.get_feature_vector(
                    hand
                )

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

                # Process only one hand.
                break

        else:

            # Reset stabilizer when hand disappears.
            self.gesture_stabilizer.reset()

        return prediction, confidence, results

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
            "hand_present": self.hand_present,
            "raw_prediction": self.last_raw_prediction,
            "confidence": (
                round(float(self.last_confidence), 3)
                if self.last_confidence is not None
                else None
            ),
            "stable_frames": len(self.gesture_stabilizer.prediction_history),
            "required_frames": self.gesture_stabilizer.required_frames,
            "landmarks": self.last_landmarks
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

        if self._owns_predictor:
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