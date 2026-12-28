import cv2
import csv
import os
from pathlib import Path
import time
import numpy as np

from backend.ai_engine.camera.camera_manager import CameraManager
from backend.ai_engine.vision.image_processor import ImageProcessor
from backend.ai_engine.vision.hand_detector import HandDetector
from backend.ai_engine.vision.landmark_extractor import LandmarkExtractor
from backend.ai_engine.vision.feature_extractor import FeatureExtractor


_DEFAULT_DATASET_PATH = str(
    Path(__file__).resolve().parents[3] / "dataset" / "raw" / "hand_gestures.csv"
)


class DatasetCollector:

    def __init__(self, dataset_path=_DEFAULT_DATASET_PATH):

        self.dataset_path = dataset_path

        self.camera = CameraManager()
        self.image_processor = ImageProcessor()
        self.hand_detector = HandDetector()
        self.landmark_extractor = LandmarkExtractor()
        self.feature_extractor = FeatureExtractor()

        self.is_collecting = False

        self.create_dataset_directory()
        self.initialize_csv()

    def create_dataset_directory(self):

        directory = os.path.dirname(self.dataset_path)

        if directory:
            os.makedirs(directory, exist_ok=True)

    def initialize_csv(self):

        if not os.path.exists(self.dataset_path):

            with open(self.dataset_path, "w", newline="") as file:

                writer = csv.writer(file)

                headers = [
                    f"feature_{i}" for i in range(68)
                ]

                headers.append("label")

                writer.writerow(headers)

    def collect_sample(self, features, label):

        if features is None:
            return False

        if label not in range(1, 12):
            raise ValueError("Gesture label must be between 1 and 11.")

        features = np.asarray(features, dtype=np.float32)

        if features.shape != (68,):
            raise ValueError("Expected exactly 68 features.")

        with open(self.dataset_path, "a", newline="") as file:

            writer = csv.writer(file)

            writer.writerow(
                features.tolist() + [label]
            )

        return True

    def start_collection(self):

        self.camera.start_camera()
        self.is_collecting = True

        try:

            while self.is_collecting:

                frame = self.camera.get_frame()

                if frame is None:
                    continue

                rgb_frame = self.image_processor.process_frame(frame)

                results = self.hand_detector.detect_hands(rgb_frame)

                if results.multi_hand_landmarks:

                    landmarks = self.landmark_extractor.extract_landmarks(
                        results
                    )

                    normalized_landmarks = self.landmark_extractor.normalize_landmarks(
                        landmarks
                    )

                    hand = normalized_landmarks[0]

                    features = self.feature_extractor.get_feature_vector(
                        hand
                    )

                    cv2.putText(
                        frame,
                        "Press 1-9 to collect gesture",
                        (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 0, 255),
                        2
                    )

                    cv2.putText(
                        frame,
                        "Press Q to quit",
                        (20, 75),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 0),
                        2
                    )

                else:
                    features = None

                frame = self.hand_detector.draw_landmarks(
                    frame,
                    results
                )

                cv2.imshow("Dataset Collector", frame)

                key = cv2.waitKey(1) & 0xFF

                if key == ord('q'):
                    break

                elif ord('1') <= key <= ord('9'):

                    label = int(chr(key))

                    if self.collect_sample(features, label):
                        print(f"Gesture {label} sample collected.")

                elif key == ord('0'):

                    if self.collect_sample(features, 10):
                        print("Gesture 10 sample collected.")

                elif key == ord('d'):

                    if self.collect_sample(features, 11):
                        print("Gesture 11 sample collected.")

        finally:
            self.close()

    def close(self):

        self.is_collecting = False

        self.camera.stop_camera()
        self.hand_detector.close()

        cv2.destroyAllWindows()

if __name__ == "__main__":
    collector = DatasetCollector()
    collector.start_collection()