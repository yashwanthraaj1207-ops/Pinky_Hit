import os
import joblib

from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import accuracy_score
from sklearn.metrics import classification_report, confusion_matrix

from backend.ai_engine.machine_learning.gesture_predictor import DEFAULT_MODEL_PATH
from backend.ai_engine.machine_learning.preprocessing import DataPreprocessor


class KNNTrainer:

    def __init__(
        self,
        model_path=DEFAULT_MODEL_PATH,
        neighbors=5
    ):

        self.model_path = model_path
        self.neighbors = neighbors

        self.model = KNeighborsClassifier(
            n_neighbors=self.neighbors,
            weights="distance",
            metric="euclidean"
        )

        self.preprocessor = DataPreprocessor()

    def train(self):

        (
            X_train,
            X_test,
            y_train,
            y_test
        ) = self.preprocessor.preprocess()

        self.model.fit(X_train, y_train)

        predictions = self.model.predict(X_test)

        accuracy = accuracy_score(
            y_test,
            predictions
        )

        print("\nClassification Report:")

        print(
            classification_report(
                y_test,
                predictions,
                labels=list(range(1, 12)),
                zero_division=0
            )
        )

        print("\nConfusion Matrix:")

        print(
            confusion_matrix(
                y_test,
                predictions,
                labels=list(range(1, 12))
            )
        )
        os.makedirs(
            os.path.dirname(self.model_path),
            exist_ok=True
        )

        joblib.dump(
            self.model,
            self.model_path
        )

        print("KNN Model Training Completed!")
        print(f"Model Accuracy: {accuracy * 100:.2f}%")

        return accuracy

    def load_model(self):

        if not os.path.exists(self.model_path):
            raise FileNotFoundError("Trained model not found.")

        self.model = joblib.load(self.model_path)

        return self.model

if __name__ == "__main__":
    trainer = KNNTrainer()
    trainer.train()
