import numpy as np


class FeatureExtractor:

    def __init__(self):
        self.feature_count = 63

    def extract_features(self, landmarks):

        if landmarks is None:
            return None

        landmarks = np.array(landmarks, dtype=np.float32)

        if landmarks.shape != (21, 3):
            raise ValueError("Expected 21 landmarks with 3 coordinates each.")

        features = landmarks.flatten()

        return features

    def calculate_finger_distances(self, landmarks):

        if landmarks is None:
            return None

        landmarks = np.array(landmarks, dtype=np.float32)

        wrist = landmarks[0]

        fingertips = [
            landmarks[4],
            landmarks[8],
            landmarks[12],
            landmarks[16],
            landmarks[20]
        ]

        distances = []

        for fingertip in fingertips:

            distance = np.linalg.norm(fingertip - wrist)

            distances.append(distance)

        return np.array(distances, dtype=np.float32)

    def get_feature_vector(self, landmarks):

        if landmarks is None:
            return None

        features = self.extract_features(landmarks)

        distances = self.calculate_finger_distances(landmarks)

        feature_vector = np.concatenate(
            (features, distances)
        )

        return feature_vector