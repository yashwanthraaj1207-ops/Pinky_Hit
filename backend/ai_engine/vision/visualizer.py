import cv2


class Visualizer:

    def __init__(self):
        self.font = cv2.FONT_HERSHEY_SIMPLEX

    def draw_hand_landmarks(self, frame, hand_detector, results):

        frame = hand_detector.draw_landmarks(frame, results)

        return frame

    def display_prediction(self, frame, symbol, confidence=None):

        if symbol is not None:

            text = f"Gesture: {'Dot' if symbol == 11 else symbol}"

            if confidence is not None:
                text += f" | Confidence: {confidence:.2f}"

            cv2.putText(
                frame,
                text,
                (20, 50),
                self.font,
                1,
                (255, 0, 0),
                2
            )

        return frame

    def display_message(self, frame, message):

        cv2.putText(
            frame,
            message,
            (20, 100),
            self.font,
            0.8,
            (255, 255, 255),
            2
        )

        return frame

    def show_frame(self, window_name, frame):

        cv2.imshow(window_name, frame)

    def close(self):

        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass
