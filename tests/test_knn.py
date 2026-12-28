import unittest
import os
import tempfile
import numpy as np

from sklearn.impute import SimpleImputer
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler

from backend.ai_engine.machine_learning.gesture_predictor import GesturePredictor


class TestKNN(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.model_path = os.path.join(
            self.temp_dir.name,
            "knn_model.pkl"
        )

        self.scaler_path = os.path.join(
            self.temp_dir.name,
            "scaler.pkl"
        )

        self.imputer_path = os.path.join(
            self.temp_dir.name,
            "imputer.pkl"
        )

        self.X = np.random.rand(
            110, 68
        ).astype(np.float32)

        self.y = np.repeat(
            np.arange(1, 12),
            10
        )

        self.imputer = SimpleImputer(strategy="median")
        X_imputed = self.imputer.fit_transform(self.X)

        self.scaler = StandardScaler()

        X_scaled = self.scaler.fit_transform(X_imputed)

        self.model = KNeighborsClassifier(
            n_neighbors=5,
            weights="distance"
        )

        self.model.fit(X_scaled, self.y)

        import joblib

        joblib.dump(self.model, self.model_path)
        joblib.dump(self.scaler, self.scaler_path)
        joblib.dump(self.imputer, self.imputer_path)

        self.predictor = GesturePredictor(
            model_path=self.model_path,
            scaler_path=self.scaler_path,
            imputer_path=self.imputer_path
        )

        self.predictor.load_model()

    def test_model_loading(self):

        self.assertIsNotNone(self.predictor.model)
        self.assertIsNotNone(self.predictor.scaler)
        self.assertIsNotNone(self.predictor.imputer)

    def test_gesture_prediction(self):

        features = self.X[0]

        prediction = self.predictor.predict(features)

        self.assertIn(prediction, range(1, 12))

    def test_prediction_with_confidence(self):

        features = self.X[0]

        gesture, confidence = self.predictor.predict_with_confidence(
            features
        )

        self.assertIn(gesture, range(1, 12))

        self.assertIsNotNone(confidence)

        self.assertGreaterEqual(confidence, 0.0)
        self.assertLessEqual(confidence, 1.0)

    def test_invalid_feature_shape(self):

        invalid_features = np.random.rand(10)

        with self.assertRaises(ValueError):

            self.predictor.predict(invalid_features)

    def test_none_input(self):

        self.assertIsNone(
            self.predictor.predict(None)
        )

    def tearDown(self):

        self.predictor.close()
        self.temp_dir.cleanup()


if __name__ == "__main__":

    unittest.main()