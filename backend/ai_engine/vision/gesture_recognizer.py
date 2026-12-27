import numpy as np
import joblib


class GestureRecognizer:

    def __init__(self):
        self.model = None
        self.valid_symbols = list(range(1, 12))

    def load_model(self, model_path):

        try:
            self.model = joblib.load(model_path)
            return True

        except FileNotFoundError:
            raise FileNotFoundError(
                f"Model file not found: {model_path}"
            )

    def predict_gesture(self, features):

        if self.model is None:
            raise RuntimeError("Gesture recognition model is not loaded.")

        if features is None:
            return None

        features = np.asarray(
            features,
            dtype=np.float32
        )

        features = features.reshape(1, -1)

        prediction = self.model.predict(features)

        predicted_symbol = int(prediction[0])

        if predicted_symbol not in self.valid_symbols:
            raise ValueError("Invalid gesture prediction.")

        return predicted_symbol

    def get_prediction_probability(self, features):

        if self.model is None:
            raise RuntimeError("Gesture recognition model is not loaded.")

        if features is None:
            return None

        features = np.asarray(
            features,
            dtype=np.float32
        ).reshape(1, -1)

        if not hasattr(self.model, "predict_proba"):
            return None

        probabilities = self.model.predict_proba(features)

        return probabilities[0]

    def close(self):

        self.model = None