import os
from pathlib import Path
import joblib
import numpy as np


MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
DEFAULT_MODEL_PATH = str(MODELS_DIR / "knn_model.pkl")
DEFAULT_SCALER_PATH = str(MODELS_DIR / "scaler.pkl")
DEFAULT_IMPUTER_PATH = str(MODELS_DIR / "imputer.pkl")
DEFAULT_IQR_CONFIG_PATH = str(MODELS_DIR / "iqr_config.pkl")


class GesturePredictor:

    def __init__(
        self,
        model_path=None,
        scaler_path=None,
        imputer_path=None,
        iqr_config_path=None,
        metadata=None,
        player_id=None
    ):

        self.model_path = str(model_path) if model_path is not None else DEFAULT_MODEL_PATH
        self.scaler_path = str(scaler_path) if scaler_path is not None else DEFAULT_SCALER_PATH
        self.imputer_path = str(imputer_path) if imputer_path is not None else DEFAULT_IMPUTER_PATH
        self.iqr_config_path = str(iqr_config_path) if iqr_config_path is not None else None

        self.model = None
        self.scaler = None
        self.imputer = None
        self.iqr_config = None

        self.player_id = player_id
        self.metadata = dict(metadata) if isinstance(metadata, dict) else {}

        self.valid_gestures = list(range(1, 12))

    def load_model(self):

        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"KNN model not found: {self.model_path}")

        if not os.path.exists(self.scaler_path):
            raise FileNotFoundError(f"Scaler file not found: {self.scaler_path}")

        if not os.path.exists(self.imputer_path):
            raise FileNotFoundError(f"Imputer file not found: {self.imputer_path}")

        self.model = joblib.load(self.model_path)
        self.scaler = joblib.load(self.scaler_path)
        self.imputer = joblib.load(self.imputer_path)

        if self.iqr_config_path and os.path.exists(self.iqr_config_path):
            self.iqr_config = joblib.load(self.iqr_config_path)
        else:
            self.iqr_config = None

    def is_loaded(self):

        return (
            self.model is not None
            and self.scaler is not None
            and self.imputer is not None
        )

    def get_model_info(self):

        metrics = self.metadata.get("metrics", {}) if isinstance(self.metadata, dict) else {}
        model_name = (
            self.metadata.get("selected_model_name")
            if isinstance(self.metadata, dict) and self.metadata.get("selected_model_name")
            else type(self.model).__name__ if self.model is not None else None
        )
        return {
            "type": "personalized" if self.player_id else "default",
            "player_id": self.player_id,
            "player_name": self.metadata.get("player_name") if isinstance(self.metadata, dict) else None,
            "selected_model_name": model_name,
            "accuracy": metrics.get("test_accuracy"),
            "macro_f1": metrics.get("macro_f1"),
            "total_samples": self.metadata.get("total_samples") if isinstance(self.metadata, dict) else None,
            "updated_at": self.metadata.get("updated_at") if isinstance(self.metadata, dict) else None,
        }

    def _transform_features(self, features):

        if (
            self.model is None
            or self.scaler is None
            or self.imputer is None
        ):
            raise RuntimeError("Model, scaler and imputer are not loaded.")

        if features is None:
            return None

        features = np.asarray(
            features,
            dtype=np.float32
        )

        if features.shape != (68,):
            raise ValueError("Expected exactly 68 features.")

        features = features.reshape(1, -1)
        imputed_features = self.imputer.transform(features)
        return self.scaler.transform(imputed_features)

    def predict(self, features):

        scaled_features = self._transform_features(features)

        if scaled_features is None:
            return None

        prediction = self.model.predict(scaled_features)

        gesture = int(prediction[0])

        if gesture not in self.valid_gestures:
            raise ValueError("Invalid gesture prediction.")

        return gesture

    def predict_with_confidence(self, features):

        scaled_features = self._transform_features(features)

        if scaled_features is None:
            return None, None

        prediction = self.model.predict(scaled_features)

        gesture = int(prediction[0])

        if gesture not in self.valid_gestures:
            raise ValueError("Invalid gesture prediction.")

        if not hasattr(self.model, "predict_proba"):
            return gesture, None

        probabilities = self.model.predict_proba(scaled_features)

        confidence = float(np.max(probabilities))

        return gesture, confidence

    def close(self):

        self.model = None
        self.scaler = None
        self.imputer = None
        self.iqr_config = None