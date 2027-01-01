"""Automatic per-player hand gesture calibration and dataset collector."""

import csv
import math
import os
import tempfile
import time
from collections import deque
from pathlib import Path

import numpy as np

from ai_engine.machine_learning.player_model_manager import (
    PlayerModelManager,
    validate_player_id,
)


DEFAULT_SAMPLES_PER_GESTURE = 1000
VALID_GESTURES = tuple(range(1, 12))
CSV_HEADERS = [f"feature_{i}" for i in range(68)] + ["label"]

GESTURE_GUIDES = {
    1: {"label": "1", "title": "Gesture 1", "hint": "Raise 1 finger (index) clearly inside the guide."},
    2: {"label": "2", "title": "Gesture 2", "hint": "Raise 2 fingers (index + middle) clearly."},
    3: {"label": "3", "title": "Gesture 3", "hint": "Raise 3 fingers (middle + ring + pinky) clearly."},
    4: {"label": "4", "title": "Gesture 4", "hint": "Raise 4 fingers (thumb tucked) clearly."},
    5: {"label": "5", "title": "Gesture 5", "hint": "Open palm with all 5 fingers clearly visible."},
    6: {"label": "6", "title": "Gesture 6", "hint": "Show your 6 sign (thumb extended, fingers curled)."},
    7: {"label": "7", "title": "Gesture 7", "hint": "Show your personal 1-hand gesture for 7."},
    8: {"label": "8", "title": "Gesture 8", "hint": "Show your personal 1-hand gesture for 8."},
    9: {"label": "9", "title": "Gesture 9", "hint": "Show your personal 1-hand gesture for 9."},
    10: {"label": "10", "title": "Gesture 10", "hint": "Show your personal 1-hand gesture for 10."},
    11: {"label": "Dot", "title": "Dot Gesture", "hint": "Show your Dot gesture clearly inside the guide."},
}

_VARIATION_COACHING = (
    (0.25, "Hold steady and keep your hand centered."),
    (0.50, "Great! Gently tilt your wrist slightly left & right."),
    (0.75, "Move your hand slightly closer and farther."),
    (1.01, "Slightly shift your hand across the guide for variety."),
)


def _format_gesture_label(gesture):
    return "Dot" if gesture == 11 else str(gesture)


class CalibrationManager:
    """Manages quality-checked, diversity-aware sample collection for 11 gestures."""

    STATUS_IDLE = "idle"
    STATUS_COLLECTING = "collecting"
    STATUS_TRANSITION = "transition"
    STATUS_PAUSED = "paused"
    STATUS_READY_TO_TRAIN = "ready_to_train"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    def __init__(
        self,
        player_model_manager=None,
        min_span=0.14,
        max_span=0.92,
        edge_margin=0.015,
        max_center_offset_x=0.36,
        max_center_offset_y=0.38,
        exact_duplicate_eps=1e-4,
        min_diversity_eps=0.004,
        recent_window_size=32,
        transition_seconds=2.5,
        clock=time.monotonic,
    ):
        self.player_model_manager = (
            player_model_manager
            if player_model_manager is not None
            else PlayerModelManager()
        )
        self.min_span = float(min_span)
        self.max_span = float(max_span)
        self.edge_margin = float(edge_margin)
        self.max_center_offset_x = float(max_center_offset_x)
        self.max_center_offset_y = float(max_center_offset_y)
        self.exact_duplicate_eps = float(exact_duplicate_eps)
        self.min_diversity_eps = float(min_diversity_eps)
        self.recent_window_size = int(recent_window_size)
        self.transition_seconds = float(transition_seconds)
        self._clock = clock

        self._reset_session_state()

    def _reset_session_state(self):
        self.status = self.STATUS_IDLE
        self.player_id = None
        self.player_name = None
        self.calibration_mode = "fresh"  # "fresh" | "append"
        self.target_per_gesture = DEFAULT_SAMPLES_PER_GESTURE
        self.target_gestures = list(VALID_GESTURES)
        self.gesture_index = 0

        self._collected_by_gesture = {}
        self._recent_vectors = deque(maxlen=self.recent_window_size)
        self._diversity_bins = set()
        self._consecutive_low_variety = 0

        self._transition_until = 0.0
        self._paused_from_status = None
        self._dataset_saved_path = None

        self.last_guidance_message = "Position your hand inside the guide box to start."
        self.last_guide_status = "idle"  # "ok" | "warn" | "error" | "idle"
        self.last_reject_reason = None
        self.last_sample_accepted = False
        self.last_hand_box = None
        self.last_landmarks = None
        self.last_diversity_score = 0.0
        self.total_rejected = 0

    def is_active(self):
        return self.status in (
            self.STATUS_COLLECTING,
            self.STATUS_TRANSITION,
            self.STATUS_PAUSED,
        )

    @property
    def current_gesture(self):
        if not self.target_gestures or self.gesture_index >= len(self.target_gestures):
            return None
        return self.target_gestures[self.gesture_index]

    def start(
        self,
        player_id,
        player_name=None,
        calibration_mode="fresh",
        target_per_gesture=DEFAULT_SAMPLES_PER_GESTURE,
        target_gestures=None,
    ):
        pid = validate_player_id(player_id)

        if calibration_mode not in ("fresh", "append"):
            raise ValueError("calibration_mode must be 'fresh' or 'append'.")

        if (
            not isinstance(target_per_gesture, int)
            or isinstance(target_per_gesture, bool)
            or not 1 <= target_per_gesture <= 5000
        ):
            raise ValueError("target_per_gesture must be an integer between 1 and 5000.")

        if calibration_mode == "fresh":
            gestures = list(VALID_GESTURES)
        else:
            if target_gestures is None:
                gestures = list(VALID_GESTURES)
            else:
                if not isinstance(target_gestures, (list, tuple)) or not target_gestures:
                    raise ValueError("target_gestures must be a non-empty list of gestures (1-11).")
                deduped = []
                for g in target_gestures:
                    if not isinstance(g, int) or isinstance(g, bool) or g not in VALID_GESTURES:
                        raise ValueError("Each gesture must be an integer between 1 and 11.")
                    if g not in deduped:
                        deduped.append(g)
                gestures = sorted(deduped)

            # Append mode requires an existing dataset; otherwise transparently start fresh.
            stats = self.player_model_manager.load_dataset_stats(pid)
            if not stats["exists"]:
                if len(gestures) < 11:
                    raise ValueError(
                        "No existing dataset found for append mode. Run a full calibration first."
                    )
                calibration_mode = "fresh"

        self._reset_session_state()
        self.player_id = pid
        self.player_name = (player_name or pid).strip()[:48] or pid
        self.calibration_mode = calibration_mode
        self.target_per_gesture = target_per_gesture
        self.target_gestures = gestures
        self.gesture_index = 0
        self._collected_by_gesture = {g: [] for g in gestures}
        self.status = self.STATUS_COLLECTING

        current = self.current_gesture
        guide = GESTURE_GUIDES[current]
        self.last_guidance_message = guide["hint"]
        self.last_guide_status = "warn"
        return self.get_state()

    def pause(self):
        if self.status in (self.STATUS_COLLECTING, self.STATUS_TRANSITION):
            self._paused_from_status = self.status
            self.status = self.STATUS_PAUSED
            self.last_guidance_message = "Calibration paused. Click Resume when ready."
            self.last_guide_status = "idle"
        return self.get_state()

    def resume(self):
        if self.status == self.STATUS_PAUSED:
            if self._paused_from_status == self.STATUS_TRANSITION:
                self._transition_until = self._clock() + self.transition_seconds
                self.status = self.STATUS_TRANSITION
            else:
                self.status = self.STATUS_COLLECTING
            self._paused_from_status = None
            current = self.current_gesture
            if current is not None:
                self.last_guidance_message = GESTURE_GUIDES[current]["hint"]
        return self.get_state()

    def skip_transition(self):
        if self.status == self.STATUS_TRANSITION:
            self._enter_next_collecting()
        return self.get_state()

    def retry_current_gesture(self):
        current = self.current_gesture
        if current is None or not self.is_active():
            return self.get_state()
        self._collected_by_gesture[current] = []
        self._recent_vectors.clear()
        self._diversity_bins.clear()
        self._consecutive_low_variety = 0
        self.status = self.STATUS_COLLECTING
        self._paused_from_status = None
        self.last_sample_accepted = False
        self.last_reject_reason = None
        self.last_diversity_score = 0.0
        self.last_guidance_message = (
            f"Cleared {_format_gesture_label(current)}. {GESTURE_GUIDES[current]['hint']}"
        )
        self.last_guide_status = "warn"
        return self.get_state()

    def cancel(self):
        self._reset_session_state()
        self.status = self.STATUS_CANCELLED
        self.last_guidance_message = "Calibration cancelled."
        return self.get_state()

    def mark_completed(self):
        if self.status == self.STATUS_READY_TO_TRAIN:
            self.status = self.STATUS_COMPLETED
        return self.get_state()

    def _enter_next_collecting(self):
        self._recent_vectors.clear()
        self._diversity_bins.clear()
        self._consecutive_low_variety = 0
        self.last_diversity_score = 0.0
        self.status = self.STATUS_COLLECTING
        current = self.current_gesture
        if current is not None:
            self.last_guidance_message = GESTURE_GUIDES[current]["hint"]
            self.last_guide_status = "warn"

    def _compute_hand_geometry(self, raw_landmarks):
        pts = np.asarray(raw_landmarks, dtype=np.float32)
        if pts.shape != (21, 3) or not np.isfinite(pts).all():
            return None, "Invalid hand landmarks detected. Keep hand steady."

        xs = pts[:, 0]
        ys = pts[:, 1]
        min_x = float(np.min(xs))
        max_x = float(np.max(xs))
        min_y = float(np.min(ys))
        max_y = float(np.max(ys))

        width = max_x - min_x
        height = max_y - min_y
        span = max(width, height)
        cx = (min_x + max_x) / 2.0
        cy = (min_y + max_y) / 2.0

        # Wrist-to-middle-MCP orientation bin (4 quadrants) for diversity tracking.
        dx = float(pts[9, 0] - pts[0, 0])
        dy = float(pts[9, 1] - pts[0, 1])
        angle = math.atan2(dy, dx)
        angle_bin = int(((angle + math.pi) / (2.0 * math.pi)) * 4.0) % 4

        box = {
            "min_x": round(min_x, 4),
            "min_y": round(min_y, 4),
            "max_x": round(max_x, 4),
            "max_y": round(max_y, 4),
            "width": round(width, 4),
            "height": round(height, 4),
            "span": round(span, 4),
            "center_x": round(cx, 4),
            "center_y": round(cy, 4),
            "angle_bin": angle_bin,
        }
        return box, None

    def _validate_hand_position(self, box):
        if box["span"] < self.min_span:
            return False, "too_far", "Move your hand closer to the camera."
        if box["span"] > self.max_span:
            return False, "too_close", "Move your hand slightly back from the camera."
        if (
            box["min_x"] < self.edge_margin
            or box["max_x"] > (1.0 - self.edge_margin)
            or box["min_y"] < self.edge_margin
            or box["max_y"] > (1.0 - self.edge_margin)
        ):
            return False, "clipped", "Keep your entire hand inside the guide box."
        if abs(box["center_x"] - 0.5) > self.max_center_offset_x:
            side = "right" if box["center_x"] < 0.5 else "left"
            return False, "off_center", f"Shift your hand slightly {side} into the guide."
        if abs(box["center_y"] - 0.5) > self.max_center_offset_y:
            direction = "down" if box["center_y"] < 0.5 else "up"
            return False, "off_center", f"Move your hand slightly {direction} into the guide."
        return True, None, None

    def _update_diversity_bins(self, box):
        gx = min(2, max(0, int((box["center_x"] - 0.2) / 0.2)))
        gy = min(2, max(0, int((box["center_y"] - 0.2) / 0.2)))
        scale_bin = min(2, max(0, int((box["span"] - self.min_span) / max(0.1, (self.max_span - self.min_span) / 3.0))))
        self._diversity_bins.add((gx, gy, scale_bin, box["angle_bin"]))
        # Reaching 12 distinct (position, scale, tilt) bins represents strong real-world variety.
        self.last_diversity_score = round(min(1.0, len(self._diversity_bins) / 12.0), 3)

    def _variation_hint(self, count):
        progress = count / max(1, self.target_per_gesture)
        for threshold, hint in _VARIATION_COACHING:
            if progress < threshold:
                return hint
        return _VARIATION_COACHING[-1][1]

    def _check_vector_diversity(self, vec):
        if not self._recent_vectors:
            return True, None

        min_dist = min(float(np.linalg.norm(vec - prev)) for prev in self._recent_vectors)
        if min_dist < self.exact_duplicate_eps:
            return False, "duplicate"

        # Slightly relax the near-duplicate threshold only after repeated rejections
        # so a steady real hand never stalls permanently, while exact duplicates stay blocked.
        effective_eps = (
            self.min_diversity_eps
            if self._consecutive_low_variety < 15
            else max(self.exact_duplicate_eps * 10.0, self.min_diversity_eps * 0.35)
        )
        if min_dist < effective_eps:
            return False, "low_variety"
        return True, None

    def _save_dataset_atomic(self):
        paths = self.player_model_manager.get_artifact_paths(self.player_id)
        dataset_path = Path(paths["dataset_path"])
        dataset_path.parent.mkdir(parents=True, exist_ok=True)

        existing_rows = []
        if self.calibration_mode == "append" and dataset_path.is_file():
            with dataset_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.reader(handle)
                header = next(reader, None)
                if header and len(header) == 69:
                    for row in reader:
                        if len(row) == 69:
                            existing_rows.append(row)

        fd, tmp_name = tempfile.mkstemp(
            prefix=".hand_gestures.",
            suffix=".tmp",
            dir=str(dataset_path.parent),
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(CSV_HEADERS)
                for row in existing_rows:
                    writer.writerow(row)
                for gesture in self.target_gestures:
                    for vec in self._collected_by_gesture.get(gesture, []):
                        writer.writerow(vec.tolist() + [gesture])
            os.replace(tmp_name, dataset_path)
        except Exception:
            if os.path.exists(tmp_name):
                os.remove(tmp_name)
            raise

        self._dataset_saved_path = str(dataset_path)
        return self._dataset_saved_path

    def evaluate_and_collect(self, raw_landmarks, features):
        """Validate one MediaPipe-extracted frame sample and record if accepted."""
        self.last_sample_accepted = False
        self.last_reject_reason = None
        self.last_hand_box = None
        self.last_landmarks = None

        if self.status == self.STATUS_TRANSITION:
            if self._clock() >= self._transition_until:
                self._enter_next_collecting()
            else:
                remaining = max(0.0, self._transition_until - self._clock())
                next_g = self.current_gesture
                next_label = _format_gesture_label(next_g) if next_g is not None else ""
                self.last_guide_status = "idle"
                self.last_guidance_message = (
                    f"Get ready for Gesture {next_label} in {remaining:.1f}s..."
                )
                return False, self.get_state()

        if self.status != self.STATUS_COLLECTING:
            return False, self.get_state()

        if raw_landmarks is None or features is None:
            self.last_guide_status = "error"
            self.last_reject_reason = "no_hand"
            self.last_guidance_message = "No hand detected. Place one hand inside the guide box."
            return False, self.get_state()

        self.last_landmarks = [
            [round(float(point[0]), 4), round(float(point[1]), 4)]
            for point in raw_landmarks
        ]

        box, geom_error = self._compute_hand_geometry(raw_landmarks)
        if geom_error is not None:
            self.last_guide_status = "error"
            self.last_reject_reason = "invalid_landmarks"
            self.last_guidance_message = geom_error
            self.total_rejected += 1
            return False, self.get_state()
        self.last_hand_box = box

        vec = np.asarray(features, dtype=np.float32)
        if vec.shape != (68,) or not np.isfinite(vec).all():
            self.last_guide_status = "error"
            self.last_reject_reason = "invalid_features"
            self.last_guidance_message = "Invalid hand feature values. Adjust lighting and hold steady."
            self.total_rejected += 1
            return False, self.get_state()

        pos_ok, pos_reason, pos_msg = self._validate_hand_position(box)
        if not pos_ok:
            self.last_guide_status = "warn"
            self.last_reject_reason = pos_reason
            self.last_guidance_message = pos_msg
            self.total_rejected += 1
            return False, self.get_state()

        div_ok, div_reason = self._check_vector_diversity(vec)
        if not div_ok:
            self._consecutive_low_variety += 1
            self.last_guide_status = "warn"
            self.last_reject_reason = div_reason
            self.last_guidance_message = (
                "Subtly tilt, rotate, or move your hand inside the guide for variety."
            )
            self.total_rejected += 1
            return False, self.get_state()

        # Accepted! Store validated 68-feature sample.
        current = self.current_gesture
        self._collected_by_gesture[current].append(vec.copy())
        self._recent_vectors.append(vec.copy())
        self._consecutive_low_variety = 0
        self._update_diversity_bins(box)
        self.last_sample_accepted = True
        self.last_guide_status = "ok"

        count = len(self._collected_by_gesture[current])
        if count >= self.target_per_gesture:
            if self.gesture_index + 1 < len(self.target_gestures):
                self.gesture_index += 1
                if self.transition_seconds > 0:
                    self.status = self.STATUS_TRANSITION
                    self._transition_until = self._clock() + self.transition_seconds
                    next_label = _format_gesture_label(self.current_gesture)
                    self.last_guidance_message = (
                        f"Gesture {_format_gesture_label(current)} complete! "
                        f"Get ready for Gesture {next_label}."
                    )
                else:
                    self._enter_next_collecting()
            else:
                self._save_dataset_atomic()
                self.status = self.STATUS_READY_TO_TRAIN
                total = sum(len(rows) for rows in self._collected_by_gesture.values())
                self.last_guidance_message = (
                    f"Collected {total} valid samples! Starting validation & KNN training..."
                )
        else:
            self.last_guidance_message = self._variation_hint(count)

        return True, self.get_state()

    def get_state(self):
        current = self.current_gesture
        gesture_counts = {
            str(g): len(self._collected_by_gesture.get(g, []))
            for g in self.target_gestures
        }
        total_collected = sum(len(v) for v in self._collected_by_gesture.values())
        total_target = len(self.target_gestures) * self.target_per_gesture

        transition_remaining = 0.0
        if self.status == self.STATUS_TRANSITION:
            transition_remaining = round(max(0.0, self._transition_until - self._clock()), 2)

        guide = GESTURE_GUIDES.get(current) if current is not None else None

        return {
            "status": self.status,
            "player_id": self.player_id,
            "player_name": self.player_name,
            "calibration_mode": self.calibration_mode,
            "target_gestures": list(self.target_gestures),
            "current_gesture": current,
            "current_gesture_label": guide["label"] if guide else None,
            "current_gesture_title": guide["title"] if guide else None,
            "current_gesture_hint": guide["hint"] if guide else None,
            "current_count": (
                len(self._collected_by_gesture.get(current, []))
                if current is not None
                else 0
            ),
            "target_per_gesture": self.target_per_gesture,
            "gesture_index": self.gesture_index,
            "total_gestures": len(self.target_gestures),
            "gesture_counts": gesture_counts,
            "total_collected": total_collected,
            "total_target": total_target,
            "diversity_score": self.last_diversity_score,
            "guide_status": self.last_guide_status,
            "guidance_message": self.last_guidance_message,
            "sample_accepted": self.last_sample_accepted,
            "reject_reason": self.last_reject_reason,
            "total_rejected": self.total_rejected,
            "transition_remaining": transition_remaining,
            "hand_present": self.last_landmarks is not None,
            "hand_box": self.last_hand_box,
            "landmarks": self.last_landmarks,
            "dataset_path": self._dataset_saved_path,
            "ready_to_train": self.status == self.STATUS_READY_TO_TRAIN,
            "completed": self.status == self.STATUS_COMPLETED,
        }
