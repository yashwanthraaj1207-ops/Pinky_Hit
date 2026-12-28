import os
from pathlib import Path
import joblib
import pandas as pd
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer


_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_ROOT.parent
_MODELS_DIR = _BACKEND_ROOT / "ai_engine" / "models"


class DataPreprocessor:

    def __init__(
        self,
        dataset_path=str(_REPO_ROOT / "dataset" / "raw" / "hand_gestures.csv"),
        processed_path=str(_REPO_ROOT / "dataset" / "processed" / "hand_gestures.csv"),
        scaler_path=str(_MODELS_DIR / "scaler.pkl"),
        imputer_path=str(_MODELS_DIR / "imputer.pkl"),
        iqr_config_path=str(_MODELS_DIR / "iqr_config.pkl"),
        max_outlier_features=5
    ):

        self.dataset_path = str(dataset_path)
        self.processed_path = str(processed_path)
        self.scaler_path = str(scaler_path)
        self.imputer_path = str(imputer_path)
        self.iqr_config_path = str(iqr_config_path)

        self.max_outlier_features = max_outlier_features

        self.imputer = SimpleImputer(strategy="median")
        self.scaler = StandardScaler()

        self.X = None
        self.y = None

        self.lower_bounds = None
        self.upper_bounds = None

    # -----------------------------------------
    # 1. LOAD DATASET
    # -----------------------------------------

    def load_dataset(self):

        if not os.path.exists(self.dataset_path):
            raise FileNotFoundError("Dataset file not found.")

        data = pd.read_csv(self.dataset_path)

        if data.empty:
            raise ValueError("Dataset is empty.")

        if "label" not in data.columns:
            raise ValueError("Label column is missing.")

        if len(data.columns) != 69:
            raise ValueError("Expected 68 features and 1 label.")

        self.X = data.drop(columns=["label"]).apply(
            pd.to_numeric,
            errors="coerce"
        ).to_numpy(dtype=np.float64)

        self.X[~np.isfinite(self.X)] = np.nan

        labels = pd.to_numeric(
            data["label"],
            errors="coerce"
        )

        if labels.isna().any():
            raise ValueError("Dataset contains invalid labels.")

        self.y = labels.to_numpy(dtype=np.int64)

        return self.X, self.y

    # -----------------------------------------
    # 2. VALIDATE DATASET
    # -----------------------------------------

    def clean_dataset(self):

        if self.X is None or self.y is None:
            raise RuntimeError("Load dataset before cleaning.")

        if not np.isin(self.y, np.arange(1, 12)).all():
            raise ValueError("Invalid gesture labels found.")

        if np.isnan(self.X).all(axis=0).any():
            raise ValueError(
                "At least one feature column contains only missing values."
            )

        return self.X, self.y

    # -----------------------------------------
    # 3. REMOVE DUPLICATES
    # -----------------------------------------

    def remove_duplicates(self):

        data = pd.DataFrame(self.X)

        data["label"] = self.y

        original_count = len(data)

        # Remove exact duplicate feature-label rows.
        data = data.drop_duplicates()

        # Identify identical feature vectors with conflicting labels.
        feature_columns = list(range(68))

        label_counts = data.groupby(
            feature_columns,
            dropna=False
        )["label"].nunique()

        conflicting_vectors = label_counts[
            label_counts > 1
        ].index

        if len(conflicting_vectors) > 0:

            feature_hashes = pd.util.hash_pandas_object(
                data[feature_columns],
                index=False
            )

            conflicting_hashes = pd.util.hash_pandas_object(
                pd.DataFrame(
                    list(conflicting_vectors),
                    columns=feature_columns
                ),
                index=False
            )

            data = data[
                ~feature_hashes.isin(conflicting_hashes)
            ]

        removed = original_count - len(data)

        self.X = data[feature_columns].to_numpy(dtype=np.float64)

        self.y = data["label"].to_numpy(dtype=np.int64)

        print(f"Duplicate/conflicting samples removed: {removed}")

        return self.X, self.y

    # -----------------------------------------
    # 4. TRAIN / TEST SPLIT
    # -----------------------------------------

    def split_dataset(self, test_size=0.2, random_state=42):

        return train_test_split(
            self.X,
            self.y,
            test_size=test_size,
            random_state=random_state,
            stratify=self.y
        )

    # -----------------------------------------
    # 5. HANDLE MISSING VALUES
    # -----------------------------------------

    def impute_features(self, X_train, X_test):

        X_train_imputed = self.imputer.fit_transform(X_train)

        X_test_imputed = self.imputer.transform(X_test)

        return X_train_imputed, X_test_imputed

    # -----------------------------------------
    # 6. IQR OUTLIER DETECTION
    # -----------------------------------------

    def calculate_iqr_bounds(self, X_train):

        Q1 = np.percentile(X_train, 25, axis=0)

        Q3 = np.percentile(X_train, 75, axis=0)

        IQR = Q3 - Q1

        self.lower_bounds = Q1 - 1.5 * IQR

        self.upper_bounds = Q3 + 1.5 * IQR

    def remove_outliers(self, X_train, y_train):

        keep_mask = np.ones(len(X_train), dtype=bool)

        print("\nGesture-wise IQR Outlier Detection:")

        for label in np.unique(y_train):

            class_indices = np.where(y_train == label)[0]

            X_class = X_train[class_indices]

            Q1 = np.percentile(X_class, 25, axis=0)
            Q3 = np.percentile(X_class, 75, axis=0)

            IQR = Q3 - Q1

            lower_bounds = Q1 - 1.5 * IQR
            upper_bounds = Q3 + 1.5 * IQR

            outlier_mask = (
                (X_class < lower_bounds) |
                (X_class > upper_bounds)
            )

            outlier_counts = np.sum(outlier_mask, axis=1)

            class_keep_mask = (
                outlier_counts <= self.max_outlier_features
            )

            # Preserve the original gesture samples
            # if filtering would leave fewer than 2.
            if np.sum(class_keep_mask) < 2:
                class_keep_mask = np.ones(
                    len(class_indices),
                    dtype=bool
                )

            keep_mask[class_indices] = class_keep_mask

            removed = np.sum(~class_keep_mask)

            print(
                f"Gesture {label}: "
                f"Original={len(class_indices)}, "
                f"Removed={removed}, "
                f"Remaining={np.sum(class_keep_mask)}"
            )

        X_clean = X_train[keep_mask]
        y_clean = y_train[keep_mask]

        print(
            f"\nTotal IQR outlier samples removed: "
            f"{np.sum(~keep_mask)}"
        )

        return X_clean, y_clean

    # -----------------------------------------
    # 7. STANDARD SCALING
    # -----------------------------------------

    def scale_features(self, X_train, X_test):

        X_train_scaled = self.scaler.fit_transform(X_train)

        X_test_scaled = self.scaler.transform(X_test)

        return X_train_scaled, X_test_scaled

    # -----------------------------------------
    # 8. SAVE PREPROCESSING MODELS
    # -----------------------------------------

    def save_artifacts(self):

        for path in (self.imputer_path, self.scaler_path, self.iqr_config_path):
            directory = os.path.dirname(path)
            if directory:
                os.makedirs(directory, exist_ok=True)

        joblib.dump(
            self.imputer,
            self.imputer_path
        )

        joblib.dump(
            self.scaler,
            self.scaler_path
        )

        joblib.dump(
            {
                "lower_bounds": self.lower_bounds,
                "upper_bounds": self.upper_bounds,
                "max_outlier_features": self.max_outlier_features
            },
            self.iqr_config_path
        )

        print("Imputer saved successfully.")
        print("Scaler saved successfully.")
        print("IQR configuration saved successfully.")

    # -----------------------------------------
    # 9. MAIN PREPROCESSING PIPELINE
    # -----------------------------------------

    def preprocess(self):

        print("\n========== DATA PREPROCESSING ==========\n")

        self.load_dataset()

        self.clean_dataset()

        print("Original samples:", len(self.X))

        self.remove_duplicates()

        print("Samples after duplicate removal:", len(self.X))

        X_train, X_test, y_train, y_test = (
            self.split_dataset()
        )

        print("\nTraining samples:", len(X_train))
        print("Testing samples:", len(X_test))

        X_train, X_test = self.impute_features(
            X_train,
            X_test
        )

        X_train, y_train = self.remove_outliers(
            X_train,
            y_train
        )

        X_train, X_test = self.scale_features(
            X_train,
            X_test
        )

        self.save_artifacts()

        print("\nPreprocessing completed successfully!")

        print("Final training samples:", len(X_train))
        print("Final testing samples:", len(X_test))

        print("\n========================================\n")

        return (
            X_train,
            X_test,
            y_train,
            y_test
        )