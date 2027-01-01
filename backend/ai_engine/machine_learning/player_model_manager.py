"""Per-player model, preprocessing artifact, metadata, and dataset storage."""

import csv
import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import joblib

from ai_engine.machine_learning.gesture_predictor import GesturePredictor


_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_ROOT.parent

DEFAULT_PLAYERS_MODELS_DIR = _BACKEND_ROOT / "ai_engine" / "models" / "players"
DEFAULT_PLAYERS_DATASETS_DIR = _REPO_ROOT / "dataset" / "players"

PLAYER_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,48}$")
_RESERVED_IDS = frozenset({
    "default",
    "shared",
    "global",
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
})

REQUIRED_ARTIFACT_KEYS = (
    "model_path",
    "scaler_path",
    "imputer_path",
    "iqr_config_path",
    "metadata_path",
)


def sanitize_player_id(raw_value):
    """Derive a safe filesystem-friendly player ID from a display name or ID."""
    if not isinstance(raw_value, str):
        raise ValueError("Player ID must be a string.")
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw_value.strip()).strip("_-")
    cleaned = cleaned[:48].lower()
    return validate_player_id(cleaned)


def validate_player_id(player_id):
    """Strictly validate player_id against path traversal and reserved names."""
    if not isinstance(player_id, str):
        raise ValueError("Player ID must be a string.")
    candidate = player_id.strip()
    if not candidate or not PLAYER_ID_RE.fullmatch(candidate):
        raise ValueError(
            "Invalid player ID. Use 1-48 letters, numbers, hyphens, or underscores."
        )
    if candidate.lower() in _RESERVED_IDS:
        raise ValueError(f"Player ID '{candidate}' is reserved.")
    return candidate


def _ensure_within_root(root_dir, target_path):
    """Ensure target_path resolves strictly inside root_dir."""
    root_resolved = Path(root_dir).resolve()
    target_resolved = Path(target_path).resolve()
    try:
        target_resolved.relative_to(root_resolved)
    except ValueError as error:
        raise ValueError("Invalid player storage path.") from error
    if target_resolved == root_resolved:
        raise ValueError("Invalid player storage path.")
    return target_resolved


def _atomic_joblib_dump(obj, target_path):
    target_path = Path(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    os.close(fd)
    try:
        joblib.dump(obj, tmp_name)
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def _atomic_json_dump(data, target_path):
    target_path = Path(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=False)
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


class PlayerModelManager:
    """Manages isolated personalized datasets, models, and metadata per player."""

    def __init__(
        self,
        models_root=DEFAULT_PLAYERS_MODELS_DIR,
        datasets_root=DEFAULT_PLAYERS_DATASETS_DIR,
    ):
        self.models_root = Path(models_root)
        self.datasets_root = Path(datasets_root)

    def get_player_model_dir(self, player_id):
        pid = validate_player_id(player_id)
        return _ensure_within_root(self.models_root, self.models_root / pid)

    def get_player_dataset_dir(self, player_id):
        pid = validate_player_id(player_id)
        return _ensure_within_root(self.datasets_root, self.datasets_root / pid)

    def get_artifact_paths(self, player_id):
        model_dir = self.get_player_model_dir(player_id)
        dataset_dir = self.get_player_dataset_dir(player_id)
        return {
            "model_dir": str(model_dir),
            "model_path": str(model_dir / "model.pkl"),
            "scaler_path": str(model_dir / "scaler.pkl"),
            "imputer_path": str(model_dir / "imputer.pkl"),
            "iqr_config_path": str(model_dir / "iqr_config.pkl"),
            "metadata_path": str(model_dir / "metadata.json"),
            "dataset_path": str(dataset_dir / "hand_gestures.csv"),
        }

    def load_metadata(self, player_id):
        paths = self.get_artifact_paths(player_id)
        meta_path = Path(paths["metadata_path"])
        if not meta_path.is_file():
            return None
        try:
            with meta_path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else None
        except (OSError, json.JSONDecodeError):
            return None

    def has_player_model(self, player_id):
        try:
            paths = self.get_artifact_paths(player_id)
        except ValueError:
            return False

        for key in REQUIRED_ARTIFACT_KEYS:
            if not Path(paths[key]).is_file():
                return False

        metadata = self.load_metadata(player_id)
        if not metadata:
            return False

        return metadata.get("feature_count", 68) == 68

    def load_dataset_stats(self, player_id):
        """Return per-gesture counts from a player's saved dataset CSV."""
        paths = self.get_artifact_paths(player_id)
        dataset_path = Path(paths["dataset_path"])
        counts = {label: 0 for label in range(1, 12)}
        total = 0

        if not dataset_path.is_file():
            return {"exists": False, "total_samples": 0, "counts": counts}

        try:
            with dataset_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.reader(handle)
                header = next(reader, None)
                if not header or len(header) != 69:
                    return {"exists": False, "total_samples": 0, "counts": counts}
                for row in reader:
                    if len(row) != 69:
                        continue
                    try:
                        label = int(float(row[-1]))
                    except ValueError:
                        continue
                    if label in counts:
                        counts[label] += 1
                        total += 1
        except OSError:
            return {"exists": False, "total_samples": 0, "counts": counts}

        return {
            "exists": total > 0,
            "total_samples": total,
            "counts": counts,
        }

    def get_player_info(self, player_id):
        pid = validate_player_id(player_id)
        has_model = self.has_player_model(pid)
        metadata = self.load_metadata(pid) if has_model else None
        dataset_stats = self.load_dataset_stats(pid)

        model_info = None
        if metadata is not None:
            metrics = metadata.get("metrics", {}) or {}
            model_info = {
                "type": "personalized",
                "player_id": pid,
                "player_name": metadata.get("player_name", pid),
                "selected_model_name": metadata.get("selected_model_name"),
                "accuracy": metrics.get("test_accuracy"),
                "macro_f1": metrics.get("macro_f1"),
                "weighted_f1": metrics.get("weighted_f1"),
                "cv_mean": metrics.get("cv_mean"),
                "cv_std": metrics.get("cv_std"),
                "inference_ms": metrics.get("inference_ms"),
                "total_samples": metadata.get("total_samples"),
                "unique_samples": metadata.get("unique_samples"),
                "samples_per_gesture": metadata.get("samples_per_gesture"),
                "updated_at": metadata.get("updated_at"),
                "created_at": metadata.get("created_at"),
                "improved": metadata.get("improved"),
                "previous_model_score": metadata.get("previous_model_score"),
                "all_model_results": metadata.get("all_model_results", []),
            }

        return {
            "player_id": pid,
            "has_model": has_model,
            "model_info": model_info,
            "has_dataset": dataset_stats["exists"],
            "dataset_total_samples": dataset_stats["total_samples"],
            "dataset_sample_counts": dataset_stats["counts"],
        }

    def save_player_artifacts_atomic(
        self,
        player_id,
        model,
        scaler,
        imputer,
        iqr_config,
        metadata,
    ):
        pid = validate_player_id(player_id)
        paths = self.get_artifact_paths(pid)
        model_dir = Path(paths["model_dir"])
        model_dir.mkdir(parents=True, exist_ok=True)

        existing_meta = self.load_metadata(pid)
        now_iso = datetime.now(timezone.utc).isoformat()
        full_metadata = {
            **metadata,
            "player_id": pid,
            "feature_count": 68,
            "labels": list(range(1, 12)),
            "created_at": (
                existing_meta.get("created_at", now_iso)
                if existing_meta
                else now_iso
            ),
            "updated_at": now_iso,
        }

        _atomic_joblib_dump(model, paths["model_path"])
        _atomic_joblib_dump(scaler, paths["scaler_path"])
        _atomic_joblib_dump(imputer, paths["imputer_path"])
        _atomic_joblib_dump(iqr_config, paths["iqr_config_path"])
        _atomic_json_dump(full_metadata, paths["metadata_path"])

        return full_metadata

    def create_predictor_for_player(self, player_id):
        """Return a freshly loaded GesturePredictor bound to the player's model."""
        pid = validate_player_id(player_id)
        if not self.has_player_model(pid):
            raise FileNotFoundError(
                f"No personalized KNN gesture model found for player '{pid}'."
            )
        paths = self.get_artifact_paths(pid)
        metadata = self.load_metadata(pid) or {}
        predictor = GesturePredictor(
            model_path=paths["model_path"],
            scaler_path=paths["scaler_path"],
            imputer_path=paths["imputer_path"],
            iqr_config_path=paths["iqr_config_path"],
            metadata=metadata,
            player_id=pid,
        )
        predictor.load_model()
        return predictor

    def list_player_profiles(self):
        if not self.models_root.is_dir():
            return []
        profiles = []
        for entry in sorted(self.models_root.iterdir()):
            if not entry.is_dir():
                continue
            try:
                pid = validate_player_id(entry.name)
            except ValueError:
                continue
            if self.has_player_model(pid):
                profiles.append(self.get_player_info(pid))
        return profiles

    def delete_player_data(self, player_id, include_dataset=False):
        pid = validate_player_id(player_id)
        model_dir = self.get_player_model_dir(pid)
        if model_dir.exists():
            shutil.rmtree(model_dir)
        if include_dataset:
            dataset_dir = self.get_player_dataset_dir(pid)
            if dataset_dir.exists():
                shutil.rmtree(dataset_dir)
