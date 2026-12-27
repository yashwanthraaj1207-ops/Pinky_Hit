import numpy as np


class LandmarkExtractor:

    def __init__(self):
        self.landmark_count = 21

    def extract_landmarks(self, results):

        if results is None:
            return None

        if not results.multi_hand_landmarks:
            return None

        all_landmarks = []

        for hand_landmarks in results.multi_hand_landmarks:

            hand_data = []

            for landmark in hand_landmarks.landmark:

                x = landmark.x
                y = landmark.y
                z = landmark.z

                hand_data.append([x, y, z])

            all_landmarks.append(hand_data)

        return np.array(all_landmarks, dtype=np.float32)

    def normalize_landmarks(self, landmarks):

        if landmarks is None:
            return None

        normalized_landmarks = []

        for hand in landmarks:

            hand = np.array(hand, dtype=np.float32)

            wrist = hand[0]

            relative_landmarks = hand - wrist

            max_value = np.max(np.abs(relative_landmarks))

            if max_value != 0:
                relative_landmarks = relative_landmarks / max_value

            normalized_landmarks.append(relative_landmarks)

        return np.array(normalized_landmarks, dtype=np.float32)

    def flatten_landmarks(self, landmarks):

        if landmarks is None:
            return None

        return landmarks.flatten()