import os
import joblib
import numpy as np

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

from backend.ai_engine.machine_learning.gesture_predictor import DEFAULT_MODEL_PATH
from backend.ai_engine.machine_learning.preprocessing import DataPreprocessor


class ModelEvaluator:

    def __init__(
        self,
        model_path=DEFAULT_MODEL_PATH
    ):

        self.model_path = model_path
        self.model = None
        self.preprocessor = DataPreprocessor()

    def load_model(self):

        if not os.path.exists(self.model_path):
            raise FileNotFoundError("Trained KNN model not found.")

        self.model = joblib.load(self.model_path)

        return self.model

    def evaluate(self):

        if self.model is None:
            self.load_model()

        (
            X_train,
            X_test,
            y_train,
            y_test
        ) = self.preprocessor.preprocess()

        predictions = self.model.predict(X_test)

        accuracy = accuracy_score(
            y_test,
            predictions
        )

        report = classification_report(
            y_test,
            predictions,
            labels=np.arange(1, 12),
            zero_division=0
        )

        matrix = confusion_matrix(
            y_test,
            predictions,
            labels=np.arange(1, 12)
        )

        print("\n========== MODEL EVALUATION ==========")

        print(f"\nAccuracy: {accuracy * 100:.2f}%")

        print("\nClassification Report:")
        print(report)

        print("\nConfusion Matrix:")
        print(matrix)

        return {
            "accuracy": accuracy,
            "classification_report": report,
            "confusion_matrix": matrix
        }