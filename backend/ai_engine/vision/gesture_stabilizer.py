from collections import deque


class GestureStabilizer:

    def __init__(self, required_frames=10, confidence_threshold=0.75):

        self.required_frames = required_frames
        self.confidence_threshold = confidence_threshold

        self.prediction_history = deque(maxlen=required_frames)

        self.confirmed_gesture = None

    def update(self, prediction, confidence=None):

        if prediction is None:
            self.reset()
            return None

        if confidence is not None:
            if confidence < self.confidence_threshold:
                self.reset()
                return None

        if prediction not in range(1, 12):
            self.reset()
            return None

        self.prediction_history.append(prediction)

        if len(self.prediction_history) < self.required_frames:
            return None

        if len(set(self.prediction_history)) == 1:

            self.confirmed_gesture = prediction

            return self.confirmed_gesture

        return None

    def reset(self):

        self.prediction_history.clear()
        self.confirmed_gesture = None

    def get_confirmed_gesture(self):

        return self.confirmed_gesture

    def close(self):

        self.reset()