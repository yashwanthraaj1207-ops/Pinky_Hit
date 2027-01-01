"""Automated dataset validation, KNN training, evaluation, and best-k selection."""

import time

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.neighbors import KNeighborsClassifier

from ai_engine.machine_learning.player_model_manager import (
    PlayerModelManager,
    validate_player_id,
)
from ai_engine.machine_learning.preprocessing import DataPreprocessor


VALID_LABELS = np.arange(1, 12)
DEFAULT_CANDIDATE_MODELS = (
    "KNN (k=3, distance)",
    "KNN (k=5, distance)",
    "KNN (k=7, distance)",
)
# Macro-F1 gap below which faster inference breaks the tie cleanly.
TIE_BREAK_F1_EPSILON = 0.0015

_KNN_NEIGHBOR_MAP = {
    "KNN (k=3, distance)": 3,
    "KNN (k=5, distance)": 5,
    "KNN (k=7, distance)": 7,
}


def build_candidate_models(candidate_names=None, random_state=42, n_train_samples=None):
    """Build distance-weighted Euclidean KNN models (matches train_knn.py)."""
    del random_state  # KNN is deterministic.
    selected_names = (
        list(candidate_names)
        if candidate_names is not None
        else list(DEFAULT_CANDIDATE_MODELS)
    )
    if not selected_names:
        raise ValueError("At least one KNN candidate configuration must be specified.")

    models = {}
    for name in selected_names:
        if name not in _KNN_NEIGHBOR_MAP:
            raise ValueError(
                f"Unsupported model '{name}'. Only KNN configurations are supported: "
                f"{list(_KNN_NEIGHBOR_MAP.keys())}"
            )
        k = _KNN_NEIGHBOR_MAP[name]
        if n_train_samples is not None and n_train_samples < k:
            k = max(1, int(n_train_samples))
        models[name] = KNeighborsClassifier(
            n_neighbors=k,
            weights="distance",
            metric="euclidean",
        )
    return models


class AdaptiveModelTrainer:
    """Validates a player's dataset, trains/evaluates KNN models, and saves the best."""

    def __init__(self, player_model_manager=None, random_state=42):
        self.player_model_manager = (
            player_model_manager
            if player_model_manager is not None
            else PlayerModelManager()
        )
        self.random_state = random_state

    def validate_dataset(
        self,
        dataset_path,
        min_samples_per_class=10,
        test_size=0.2,
    ):
        """Load and validate a 69-column gesture CSV using DataPreprocessor."""
        preprocessor = DataPreprocessor(dataset_path=dataset_path)
        X_raw, y_raw = preprocessor.load_dataset()
        preprocessor.clean_dataset()

        original_count = int(len(X_raw))
        missing_values = int(np.isnan(X_raw).sum())

        unique_before = np.unique(y_raw)
        missing_labels = sorted(set(VALID_LABELS.tolist()) - set(unique_before.tolist()))
        if missing_labels:
            raise ValueError(
                f"Dataset is missing gesture classes: {missing_labels}."
            )

        X_dedup, y_dedup = preprocessor.remove_duplicates()
        unique_count = int(len(X_dedup))
        duplicates_removed = original_count - unique_count

        class_counts = {
            int(label): int(np.sum(y_dedup == label))
            for label in VALID_LABELS
        }
        empty_or_small = {
            label: count
            for label, count in class_counts.items()
            if count < min_samples_per_class
        }
        if empty_or_small:
            raise ValueError(
                "Insufficient unique valid samples for gesture(s): "
                f"{empty_or_small} (minimum {min_samples_per_class} per class)."
            )

        # Ensure every class has at least 2 samples for stratified split.
        min_count = min(class_counts.values())
        max_count = max(class_counts.values())
        if min_count < 2:
            raise ValueError("Each gesture class needs at least 2 unique samples.")

        # Near-zero variance feature diagnostics (informational).
        col_stds = np.nanstd(X_dedup, axis=0)
        constant_features = int(np.sum(col_stds < 1e-8))

        # Per-class variance diagnostics (ensures gestures aren't collapsed duplicates).
        per_class_mean_std = {}
        for label in VALID_LABELS:
            cls_rows = X_dedup[y_dedup == label]
            per_class_mean_std[int(label)] = round(
                float(np.mean(np.nanstd(cls_rows, axis=0))),
                5,
            )

        # Compute IQR outlier diagnostics on clean data (never mutating valid gestures).
        iqr_config = preprocessor.compute_iqr_config(X_dedup)
        lower = np.asarray(iqr_config["lower_bounds"], dtype=np.float64)
        upper = np.asarray(iqr_config["upper_bounds"], dtype=np.float64)
        with np.errstate(invalid="ignore"):
            outlier_mask = (X_dedup < lower) | (X_dedup > upper)
        outlier_counts_per_row = np.sum(outlier_mask, axis=1)
        flagged_outlier_rows = int(
            np.sum(outlier_counts_per_row > iqr_config["max_outlier_features"])
        )

        # Ensure test_size leaves at least 1 sample per class in train & test.
        effective_test_size = test_size
        if int(min_count * effective_test_size) < 1:
            effective_test_size = max(11 / max(unique_count, 1), test_size)

        report = {
            "original_samples": original_count,
            "unique_samples": unique_count,
            "duplicates_or_conflicts_removed": duplicates_removed,
            "missing_or_nonfinite_values": missing_values,
            "constant_features": constant_features,
            "flagged_outlier_rows": flagged_outlier_rows,
            "class_counts": class_counts,
            "min_per_class": min_count,
            "max_per_class": max_count,
            "balance_ratio": round(float(min_count / max_count), 4) if max_count else 0.0,
            "per_class_mean_std": per_class_mean_std,
            "effective_test_size": round(float(effective_test_size), 4),
        }
        return preprocessor, X_dedup, y_dedup, report

    @staticmethod
    def _select_best_result(results):
        """Select best KNN configuration by macro-F1, CV stability, accuracy, then latency."""
        if not results:
            raise ValueError("No trained KNN model results to select from.")

        top_f1 = max(item["macro_f1"] for item in results)
        contenders = [
            item for item in results
            if (top_f1 - item["macro_f1"]) <= TIE_BREAK_F1_EPSILON
        ]

        # Among F1 contenders, prefer meaningfully higher CV stability, then accuracy, then speed.
        top_cv = max(item["cv_mean"] for item in contenders)
        cv_contenders = [
            item for item in contenders
            if (top_cv - item["cv_mean"]) <= TIE_BREAK_F1_EPSILON
        ]

        best = max(
            cv_contenders,
            key=lambda item: (
                item["test_accuracy"],
                item["macro_f1"],
                -item["inference_ms"],
            ),
        )
        return best

    def train_and_select(
        self,
        player_id,
        dataset_path=None,
        player_name=None,
        progress_callback=None,
        candidate_names=None,
        min_samples_per_class=10,
        test_size=0.2,
        cv_folds=3,
    ):
        """Run full validate -> split -> preprocess -> train KNN -> evaluate -> select -> save."""
        pid = validate_player_id(player_id)
        paths = self.player_model_manager.get_artifact_paths(pid)
        csv_path = str(dataset_path) if dataset_path is not None else paths["dataset_path"]

        def emit(stage, percent, message, extra=None):
            if progress_callback is None:
                return
            payload = {
                "stage": stage,
                "percent": int(percent),
                "message": message,
                "player_id": pid,
            }
            if extra:
                payload.update(extra)
            progress_callback(payload)

        emit("validating", 8, "Validating personalised dataset...")
        preprocessor, _, _, validation_report = self.validate_dataset(
            dataset_path=csv_path,
            min_samples_per_class=min_samples_per_class,
            test_size=test_size,
        )

        # Stratified split + leakage-free fit on train split ONLY.
        emit(
            "preprocessing",
            18,
            f"Preprocessing {validation_report['unique_samples']} valid unique samples...",
            {"validation_report": validation_report},
        )
        X_train, X_test, y_train, y_test = preprocessor.split_dataset(
            test_size=validation_report["effective_test_size"],
            random_state=self.random_state,
        )
        X_train, X_test = preprocessor.impute_features(X_train, X_test)
        X_train, X_test = preprocessor.scale_features(X_train, X_test)
        iqr_config = preprocessor.compute_iqr_config(X_train)

        # Keep CV fold count feasible for small test datasets.
        min_train_class = int(min(np.sum(y_train == label) for label in VALID_LABELS))
        effective_cv = min(cv_folds, min_train_class) if min_train_class >= 2 else 0
        cv_splitter = (
            StratifiedKFold(
                n_splits=effective_cv,
                shuffle=True,
                random_state=self.random_state,
            )
            if effective_cv >= 2
            else None
        )

        candidates = build_candidate_models(
            candidate_names=candidate_names,
            random_state=self.random_state,
            n_train_samples=len(X_train),
        )
        total_candidates = len(candidates)
        trained_models = {}
        results = []

        for idx, (name, model) in enumerate(candidates.items(), start=1):
            progress_pct = 24 + int(((idx - 1) / max(1, total_candidates)) * 56)
            emit("training", progress_pct, f"Training {name} ({idx}/{total_candidates})...")

            t_start = time.perf_counter()
            model.fit(X_train, y_train)
            train_time_s = time.perf_counter() - t_start

            # Measure inference latency per sample on held-out split.
            t_pred = time.perf_counter()
            y_pred = model.predict(X_test)
            infer_ms = ((time.perf_counter() - t_pred) * 1000.0) / max(1, len(X_test))

            acc = float(accuracy_score(y_test, y_pred))
            macro_f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
            weighted_f1 = float(
                f1_score(y_test, y_pred, average="weighted", zero_division=0)
            )

            if cv_splitter is not None:
                cv_model = build_candidate_models(
                    candidate_names=[name],
                    random_state=self.random_state,
                    n_train_samples=int(len(X_train) * (effective_cv - 1) / effective_cv),
                )[name]
                cv_scores = cross_val_score(
                    cv_model,
                    X_train,
                    y_train,
                    cv=cv_splitter,
                    scoring="f1_macro",
                )
                cv_mean = float(np.mean(cv_scores))
                cv_std = float(np.std(cv_scores))
            else:
                cv_mean = macro_f1
                cv_std = 0.0

            trained_models[name] = (model, y_pred)
            results.append({
                "name": name,
                "test_accuracy": round(acc, 5),
                "macro_f1": round(macro_f1, 5),
                "weighted_f1": round(weighted_f1, 5),
                "cv_mean": round(cv_mean, 5),
                "cv_std": round(cv_std, 5),
                "train_time_s": round(train_time_s, 3),
                "inference_ms": round(infer_ms, 5),
            })

        emit("evaluating", 86, "Evaluating KNN models and selecting the best performer...")
        best_result = self._select_best_result(results)
        best_name = best_result["name"]
        best_model, best_preds = trained_models[best_name]

        report_dict = classification_report(
            y_test,
            best_preds,
            labels=VALID_LABELS,
            output_dict=True,
            zero_division=0,
        )
        matrix = confusion_matrix(
            y_test,
            best_preds,
            labels=VALID_LABELS,
        ).tolist()

        # Compare against player's previous personalized model if one existed.
        previous_meta = self.player_model_manager.load_metadata(pid)
        previous_score = None
        improved = None
        if previous_meta and isinstance(previous_meta.get("metrics"), dict):
            previous_score = previous_meta["metrics"].get("macro_f1")
            if previous_score is not None:
                improved = bool(best_result["macro_f1"] >= float(previous_score))

        # Sort leaderboard for clean display.
        sorted_results = sorted(
            results,
            key=lambda item: (item["macro_f1"], item["cv_mean"], item["test_accuracy"]),
            reverse=True,
        )

        emit("saving", 94, f"Saving best KNN model ({best_name}) for {player_name or pid}...")
        metadata = {
            "player_name": (player_name or pid).strip()[:48],
            "selected_model_name": best_name,
            "metrics": {
                "test_accuracy": best_result["test_accuracy"],
                "macro_f1": best_result["macro_f1"],
                "weighted_f1": best_result["weighted_f1"],
                "cv_mean": best_result["cv_mean"],
                "cv_std": best_result["cv_std"],
                "inference_ms": best_result["inference_ms"],
                "cv_folds": effective_cv,
            },
            "all_model_results": sorted_results,
            "confusion_matrix": matrix,
            "classification_report": report_dict,
            "validation_report": validation_report,
            "total_samples": validation_report["original_samples"],
            "unique_samples": validation_report["unique_samples"],
            "samples_per_gesture": validation_report["class_counts"],
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "previous_model_score": previous_score,
            "improved": improved,
        }

        saved_metadata = self.player_model_manager.save_player_artifacts_atomic(
            player_id=pid,
            model=best_model,
            scaler=preprocessor.scaler,
            imputer=preprocessor.imputer,
            iqr_config=iqr_config,
            metadata=metadata,
        )

        result_payload = {
            "player_id": pid,
            "player_name": saved_metadata["player_name"],
            "selected_model_name": best_name,
            "metrics": saved_metadata["metrics"],
            "all_model_results": sorted_results,
            "validation_report": validation_report,
            "total_samples": saved_metadata["total_samples"],
            "unique_samples": saved_metadata["unique_samples"],
            "samples_per_gesture": saved_metadata["samples_per_gesture"],
            "previous_model_score": previous_score,
            "improved": improved,
            "updated_at": saved_metadata["updated_at"],
            "artifact_paths": paths,
        }
        emit("complete", 100, f"KNN model ready! Best: {best_name}", {"result": result_payload})
        return result_payload
