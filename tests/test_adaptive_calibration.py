"""Tests for player-specific adaptive gesture recognition and auto-calibration."""

import asyncio
import base64
import csv
import http.client
import json
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np
import pytest
import websockets

from ai_engine.machine_learning.adaptive_trainer import AdaptiveModelTrainer
from ai_engine.machine_learning.calibration_manager import (
    CSV_HEADERS,
    DEFAULT_SAMPLES_PER_GESTURE,
    CalibrationManager,
)
from ai_engine.machine_learning.gesture_predictor import GesturePredictor
from ai_engine.machine_learning.player_model_manager import (
    PlayerModelManager,
    sanitize_player_id,
    validate_player_id,
)
from ai_engine.vision.vision_pipeline import (
    MODE_CALIBRATION,
    MODE_GAMEPLAY,
    VisionPipeline,
)
from communication.server import GameServer, HeadSupportingServerConnection
from communication.vision_game_bridge import VisionGameBridge


def _make_hand_landmarks(center_x=0.5, center_y=0.5, scale=0.22, tilt=0.0, gesture_shift=0.0, rng=None):
    """Build synthetic 21x3 normalized image landmarks inside the camera frame."""
    if rng is None:
        rng = np.random.default_rng(0)
    cos_t = np.cos(tilt)
    sin_t = np.sin(tilt)
    pts = []
    for i in range(21):
        finger = (i - 1) // 4 if i > 0 else 0
        joint = (i - 1) % 4 + 1 if i > 0 else 0
        lx = (finger - 2.0) * 0.22 if i > 0 else 0.0
        ly = -joint * (0.28 + 0.04 * np.sin(gesture_shift + finger)) if i > 0 else 0.35
        lz = -0.02 * joint + 0.05 * np.cos(gesture_shift * 0.7 + i * 0.3)
        rx = lx * cos_t - ly * sin_t
        ry = lx * sin_t + ly * cos_t
        pts.append([
            float(center_x + rx * scale + rng.normal(0, 0.002)),
            float(center_y + ry * scale + rng.normal(0, 0.002)),
            float(lz + rng.normal(0, 0.002)),
        ])
    return np.asarray(pts, dtype=np.float32)


def _make_feature_vector(label, rng):
    """Create a well-separated 68-feature sample for a given gesture label (1..11)."""
    base = np.zeros(68, dtype=np.float32)
    base[(label - 1) * 5 % 63] = 2.5
    base[(label * 3) % 63] = -1.8
    base[63 + (label % 5)] = 1.2 + label * 0.1
    noise = rng.normal(0, 0.08, size=68).astype(np.float32)
    return base + noise


def _write_synthetic_dataset(csv_path, per_class=20, seed=42):
    rng = np.random.default_rng(seed)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADERS)
        for label in range(1, 12):
            for _ in range(per_class):
                vec = _make_feature_vector(label, rng)
                writer.writerow(vec.tolist() + [label])
    return csv_path


def _make_fake_mp_results(raw_hand):
    lm_objs = [SimpleNamespace(x=float(p[0]), y=float(p[1]), z=float(p[2])) for p in raw_hand]
    return SimpleNamespace(multi_hand_landmarks=[SimpleNamespace(landmark=lm_objs)])


def _make_jpeg_base64(width=160, height=120):
    image = np.full((height, width, 3), (60, 120, 180), dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
    assert ok
    return base64.b64encode(encoded.tobytes()).decode("ascii")


def _http_request(port, method, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path)
        resp = conn.getresponse()
        body = resp.read()
        return resp.status, body
    finally:
        conn.close()


async def _start_test_server(tmp_path, **kwargs):
    manager = PlayerModelManager(
        models_root=tmp_path / "models" / "players",
        datasets_root=tmp_path / "dataset" / "players",
    )
    trainer = AdaptiveModelTrainer(player_model_manager=manager)
    server = GameServer(
        host="127.0.0.1",
        port=0,
        player_model_manager=manager,
        trainer=trainer,
        min_calibration_frame_interval=0.0,
        calibration_transition_seconds=0.0,
        **kwargs,
    )
    server.is_running = True
    await server.ensure_model_loaded()

    ws_server = await websockets.serve(
        server.websocket_manager.handle_client,
        server.host,
        server.port,
        process_request=server.process_request,
        create_connection=HeadSupportingServerConnection,
        max_size=2 * 1024 * 1024,
    )
    server.websocket_manager.on_message = server.handle_message
    server.websocket_manager.on_disconnect = server.handle_disconnect
    server.websocket_manager.server = ws_server
    port = ws_server.sockets[0].getsockname()[1]
    return server, port, manager, trainer


# ==================================================
# 1. PLAYER ID VALIDATION & STORAGE
# ==================================================

@pytest.mark.parametrize("bad_id", [
    "", "   ", "../evil", "a/b", "a\\b", "player.1", "default", "CON", "x" * 49, "a b",
])
def test_validate_player_id_rejects_unsafe_or_reserved(bad_id):
    with pytest.raises(ValueError):
        validate_player_id(bad_id)


def test_sanitize_player_id():
    assert sanitize_player_id("  Ms. Pinky! ") == "ms_pinky"
    assert sanitize_player_id("Player-42") == "player-42"


def test_player_model_manager_lifecycle(tmp_path):
    manager = PlayerModelManager(
        models_root=tmp_path / "models",
        datasets_root=tmp_path / "datasets",
    )
    assert manager.has_player_model("alice") is False
    info = manager.get_player_info("alice")
    assert info["has_model"] is False
    assert info["has_dataset"] is False

    # Train and persist a real personalized KNN model.
    csv_path = _write_synthetic_dataset(tmp_path / "datasets" / "alice" / "hand_gestures.csv", per_class=16)
    trainer = AdaptiveModelTrainer(player_model_manager=manager)
    result = trainer.train_and_select(
        player_id="alice",
        dataset_path=csv_path,
        player_name="Alice",
        min_samples_per_class=10,
    )
    assert manager.has_player_model("alice") is True
    assert manager.has_player_model("bob") is False
    assert result["selected_model_name"] in {
        "KNN (k=3, distance)",
        "KNN (k=5, distance)",
        "KNN (k=7, distance)",
    }

    predictor = manager.create_predictor_for_player("alice")
    assert predictor.is_loaded()
    assert predictor.iqr_config is not None
    assert predictor.get_model_info()["type"] == "personalized"
    assert predictor.get_model_info()["player_id"] == "alice"

    rng = np.random.default_rng(7)
    pred, conf = predictor.predict_with_confidence(_make_feature_vector(6, rng))
    assert pred == 6
    assert 0.0 <= conf <= 1.0
    predictor.close()

    # Corrupt metadata should mark model unavailable.
    meta_path = manager.get_artifact_paths("alice")["metadata_path"]
    with open(meta_path, "w", encoding="utf-8") as handle:
        handle.write("{corrupt json")
    assert manager.has_player_model("alice") is False


# ==================================================
# 2. CALIBRATION MANAGER (QUALITY, DIVERSITY, MODES)
# ==================================================

def test_calibration_manager_default_target_is_1000_per_gesture(tmp_path):
    manager = PlayerModelManager(models_root=tmp_path / "m", datasets_root=tmp_path / "d")
    cal = CalibrationManager(player_model_manager=manager)
    state = cal.start(player_id="newbie", player_name="Newbie")
    assert state["target_per_gesture"] == DEFAULT_SAMPLES_PER_GESTURE == 1000
    assert state["total_target"] == 11000
    assert state["total_gestures"] == 11


def test_calibration_quality_and_duplicate_rejection(tmp_path):
    manager = PlayerModelManager(models_root=tmp_path / "m", datasets_root=tmp_path / "d")
    cal = CalibrationManager(player_model_manager=manager, transition_seconds=0.0)
    cal.start(player_id="alice", target_per_gesture=5)
    rng = np.random.default_rng(1)

    # No hand detected.
    ok, state = cal.evaluate_and_collect(None, None)
    assert ok is False and state["reject_reason"] == "no_hand"

    # Too far (small span).
    far_hand = _make_hand_landmarks(scale=0.05, rng=rng)
    vec = _make_feature_vector(1, rng)
    ok, state = cal.evaluate_and_collect(far_hand, vec)
    assert ok is False and state["reject_reason"] == "too_far"

    # Off-center hand.
    off_hand = _make_hand_landmarks(center_x=0.05, scale=0.22, rng=rng)
    ok, state = cal.evaluate_and_collect(off_hand, vec)
    assert ok is False and state["reject_reason"] in {"clipped", "off_center"}

    # Valid sample accepted.
    good_hand = _make_hand_landmarks(center_x=0.5, center_y=0.5, scale=0.25, rng=rng)
    ok, state = cal.evaluate_and_collect(good_hand, vec)
    assert ok is True and state["current_count"] == 1

    # Exact duplicate rejected.
    ok, state = cal.evaluate_and_collect(good_hand, vec.copy())
    assert ok is False and state["reject_reason"] == "duplicate"
    assert state["current_count"] == 1


def test_calibration_pause_resume_retry_and_fresh_then_append(tmp_path):
    manager = PlayerModelManager(models_root=tmp_path / "m", datasets_root=tmp_path / "d")
    cal = CalibrationManager(player_model_manager=manager, transition_seconds=0.0)
    cal.start(player_id="alice", target_per_gesture=3)
    rng = np.random.default_rng(9)

    # Collect 2 samples for gesture 1, pause, verify ignored, retry clears gesture 1.
    for _ in range(2):
        ok, _ = cal.evaluate_and_collect(_make_hand_landmarks(rng=rng), _make_feature_vector(1, rng))
        assert ok
    cal.pause()
    ok, st = cal.evaluate_and_collect(_make_hand_landmarks(rng=rng), _make_feature_vector(1, rng))
    assert ok is False and st["status"] == "paused"
    cal.resume()
    st = cal.retry_current_gesture()
    assert st["current_count"] == 0

    # Complete all 11 gestures (33 total samples).
    for g in range(1, 12):
        for s in range(3):
            hand = _make_hand_landmarks(
                center_x=0.45 + 0.05 * s,
                tilt=0.15 * s,
                scale=0.24 + 0.03 * s,
                rng=rng,
            )
            ok, st = cal.evaluate_and_collect(hand, _make_feature_vector(g, rng))
            assert ok

    assert st["ready_to_train"] is True
    assert st["total_collected"] == 33
    stats_after_fresh = manager.load_dataset_stats("alice")
    assert stats_after_fresh["total_samples"] == 33
    assert all(stats_after_fresh["counts"][g] == 3 for g in range(1, 12))

    # Append 2 new samples ONLY for gesture 1 and 11 (Dot).
    cal.start(
        player_id="alice",
        calibration_mode="append",
        target_per_gesture=2,
        target_gestures=[1, 11],
    )
    for g in (1, 11):
        for _ in range(2):
            ok, st = cal.evaluate_and_collect(_make_hand_landmarks(rng=rng), _make_feature_vector(g, rng))
            assert ok

    assert st["ready_to_train"] is True
    stats_after_append = manager.load_dataset_stats("alice")
    assert stats_after_append["total_samples"] == 37
    assert stats_after_append["counts"][1] == 5
    assert stats_after_append["counts"][11] == 5
    assert stats_after_append["counts"][2] == 3


def test_calibration_transition_countdown_prevents_bleed(tmp_path):
    now = [100.0]
    manager = PlayerModelManager(models_root=tmp_path / "m", datasets_root=tmp_path / "d")
    cal = CalibrationManager(
        player_model_manager=manager,
        transition_seconds=2.5,
        clock=lambda: now[0],
    )
    cal.start(player_id="alice", target_per_gesture=2)
    rng = np.random.default_rng(3)

    for _ in range(2):
        ok, st = cal.evaluate_and_collect(_make_hand_landmarks(rng=rng), _make_feature_vector(1, rng))
        assert ok

    assert st["status"] == "transition"
    assert st["current_gesture"] == 2

    # Frame during countdown must NOT be recorded for gesture 2.
    now[0] = 101.0
    ok, st = cal.evaluate_and_collect(_make_hand_landmarks(rng=rng), _make_feature_vector(1, rng))
    assert ok is False and st["current_count"] == 0

    # After countdown expires, collection resumes for gesture 2.
    now[0] = 103.0
    ok, st = cal.evaluate_and_collect(_make_hand_landmarks(rng=rng), _make_feature_vector(2, rng))
    assert ok is True and st["current_count"] == 1


# ==================================================
# 3. ADAPTIVE TRAINER VALIDATION & SELECTION
# ==================================================

def test_trainer_rejects_missing_class_and_removes_duplicates(tmp_path):
    manager = PlayerModelManager(models_root=tmp_path / "m", datasets_root=tmp_path / "d")
    trainer = AdaptiveModelTrainer(player_model_manager=manager)

    # Missing gesture 11 -> ValueError.
    bad_csv = tmp_path / "missing_class.csv"
    rng = np.random.default_rng(0)
    with bad_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADERS)
        for label in range(1, 11):
            for _ in range(12):
                writer.writerow(_make_feature_vector(label, rng).tolist() + [label])

    with pytest.raises(ValueError, match="missing gesture classes"):
        trainer.validate_dataset(bad_csv)

    # Conflicting & duplicate rows are stripped cleanly.
    dup_csv = _write_synthetic_dataset(tmp_path / "dup.csv", per_class=14)
    conflict_vec = _make_feature_vector(1, np.random.default_rng(99)).tolist()
    with dup_csv.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(conflict_vec + [1])
        writer.writerow(conflict_vec + [2])  # conflict!
        writer.writerow(conflict_vec + [1])  # duplicate of conflict!

    _, _, _, report = trainer.validate_dataset(dup_csv, min_samples_per_class=10)
    assert report["duplicates_or_conflicts_removed"] == 3
    assert report["flagged_outlier_rows"] >= 0


def test_trainer_rejects_non_knn_models_and_evaluates_knn_only(tmp_path):
    manager = PlayerModelManager(models_root=tmp_path / "m", datasets_root=tmp_path / "d")
    trainer = AdaptiveModelTrainer(player_model_manager=manager)
    csv_path = _write_synthetic_dataset(tmp_path / "d" / "bob" / "hand_gestures.csv", per_class=18)

    with pytest.raises(ValueError, match="Only KNN"):
        trainer.train_and_select(
            player_id="bob",
            dataset_path=csv_path,
            candidate_names=["RandomForest"],
            min_samples_per_class=10,
        )

    stages = []
    result = trainer.train_and_select(
        player_id="bob",
        dataset_path=csv_path,
        player_name="Bob",
        progress_callback=lambda p: stages.append(p["stage"]),
        min_samples_per_class=10,
    )
    assert "validating" in stages and "training" in stages and "complete" in stages
    assert len(result["all_model_results"]) == 3
    assert all(item["name"].startswith("KNN") for item in result["all_model_results"])
    assert result["selected_model_name"].startswith("KNN")
    assert result["metrics"]["test_accuracy"] >= 0.9
    assert result["metrics"]["macro_f1"] >= 0.9
    assert result["previous_model_score"] is None

    # Second training records previous_model_score & improved flag.
    second = trainer.train_and_select(
        player_id="bob",
        dataset_path=csv_path,
        player_name="Bob",
        candidate_names=["KNN (k=5, distance)"],
        min_samples_per_class=10,
    )
    assert second["previous_model_score"] is not None
    assert isinstance(second["improved"], bool)


# ==================================================
# 4. VISION PIPELINE MODES & SHARED PREDICTOR SAFETY
# ==================================================

def test_vision_pipeline_separates_calibration_and_gameplay_modes(tmp_path):
    manager = PlayerModelManager(models_root=tmp_path / "m", datasets_root=tmp_path / "d")
    shared = GesturePredictor()
    shared.load_model()
    shared_model_obj = shared.model

    pipeline = VisionPipeline(
        gesture_predictor=shared,
        player_model_manager=manager,
        calibration_manager=CalibrationManager(player_model_manager=manager, transition_seconds=0.0),
    )
    try:
        assert pipeline.get_mode() == MODE_GAMEPLAY

        # Reuse exact component instances across calibration and gameplay.
        det_id = id(pipeline.hand_detector)
        ext_id = id(pipeline.landmark_extractor)
        feat_id = id(pipeline.feature_extractor)

        pipeline.start_calibration(player_id="alice", target_per_gesture=12)
        assert pipeline.get_mode() == MODE_CALIBRATION

        rng = np.random.default_rng(123)
        blank = np.zeros((240, 320, 3), dtype=np.uint8)

        # Mock hand_detector.detect_hands so we exercise the real pipeline extraction!
        for g in range(1, 12):
            for s in range(12):
                fake_hand = _make_hand_landmarks(
                    center_x=0.45 + 0.01 * s,
                    tilt=0.08 * s,
                    scale=0.25 + 0.005 * s,
                    gesture_shift=float(g),
                    rng=rng,
                )
                with patch.object(
                    pipeline.hand_detector,
                    "detect_hands",
                    return_value=_make_fake_mp_results(fake_hand),
                ):
                    _, pred = pipeline.process_image(blank, draw=False)
                    # Gameplay prediction MUST be suppressed in calibration mode!
                    assert pred is None
                    assert pipeline.last_raw_prediction is None
                    assert len(pipeline.gesture_stabilizer.prediction_history) == 0

        assert pipeline.get_calibration_state()["ready_to_train"] is True
        assert id(pipeline.hand_detector) == det_id
        assert id(pipeline.landmark_extractor) == ext_id
        assert id(pipeline.feature_extractor) == feat_id

        # Train & auto-load alice's personalized KNN model inside VisionPipeline.
        train_result = pipeline.train_player_model(
            player_id="alice",
            min_samples_per_class=10,
            load_after_training=True,
        )
        assert pipeline.get_mode() == MODE_GAMEPLAY
        assert pipeline.get_active_model_info()["type"] == "personalized"
        assert pipeline.get_active_model_info()["player_id"] == "alice"
        assert train_result["metrics"]["test_accuracy"] >= 0.85

        # CRITICAL: shared global predictor must be completely untouched!
        assert shared.is_loaded()
        assert shared.model is shared_model_obj
        assert shared.player_id is None

        # Gameplay prediction now runs with Alice's personalized model.
        test_hand = _make_hand_landmarks(center_x=0.5, tilt=0.0, scale=0.26, gesture_shift=3.0, rng=rng)
        with patch.object(
            pipeline.hand_detector,
            "detect_hands",
            return_value=_make_fake_mp_results(test_hand),
        ):
            pipeline.process_image(blank, draw=False)
            assert pipeline.last_raw_prediction == 3
    finally:
        pipeline.close()
        shared.close()


# ==================================================
# 5. END-TO-END WEBSOCKET SERVER & MULTI-PLAYER ISOLATION
# ==================================================

def test_server_websocket_calibration_and_personalized_gameplay(tmp_path):
    async def run():
        server, port, manager, trainer = await _start_test_server(tmp_path)
        ws_url = f"ws://127.0.0.1:{port}/ws"

        # Pre-train player "alice" with a distinct dataset.
        alice_csv = _write_synthetic_dataset(
            manager.get_player_dataset_dir("alice") / "hand_gestures.csv",
            per_class=14,
            seed=11,
        )
        trainer.train_and_select(
            player_id="alice",
            dataset_path=alice_csv,
            player_name="Alice",
            candidate_names=["KNN (k=5, distance)"],
            min_samples_per_class=10,
        )

        try:
            async with websockets.connect(ws_url) as client_alice, websockets.connect(ws_url) as client_new:
                # Returning player check -> has_model=True.
                await client_alice.send(json.dumps({
                    "type": "check_player_model",
                    "payload": {"player_id": "alice", "player_name": "Alice"},
                }))
                alice_status = json.loads(await client_alice.recv())
                assert alice_status["type"] == "player_model_status"
                assert alice_status["data"]["has_model"] is True
                assert alice_status["data"]["model_info"]["type"] == "personalized"

                # New player check -> has_model=False.
                await client_new.send(json.dumps({
                    "type": "check_player_model",
                    "payload": {"player_id": "charlie", "player_name": "Charlie"},
                }))
                new_status = json.loads(await client_new.recv())
                assert new_status["type"] == "player_model_status"
                assert new_status["data"]["has_model"] is False

                # Invalid player_id rejected safely.
                await client_new.send(json.dumps({
                    "type": "check_player_model",
                    "payload": {"player_id": "../escape"},
                }))
                err = json.loads(await client_new.recv())
                assert err["type"] == "error"

                # Alice starts a match -> automatically loads Alice's personalized model,
                # while server.shared_predictor stays untouched!
                await client_alice.send(json.dumps({
                    "type": "start_game",
                    "payload": {
                        "difficulty": "medium",
                        "total_overs": 2,
                        "max_wickets": 3,
                        "toss_choice": "even",
                        "decision": "bat",
                        "player_id": "alice",
                    },
                }))
                started = json.loads(await client_alice.recv())
                assert started["type"] == "game_started"
                assert started["data"]["model_info"]["type"] == "personalized"
                assert started["data"]["model_info"]["player_id"] == "alice"

                # Charlie starts calibration -> pause -> resume -> retry -> cancel.
                await client_new.send(json.dumps({
                    "type": "start_calibration",
                    "payload": {
                        "player_id": "charlie",
                        "player_name": "Charlie",
                        "target_per_gesture": 5,
                    },
                }))
                cal_started = json.loads(await client_new.recv())
                assert cal_started["type"] == "calibration_started"
                assert cal_started["data"]["current_gesture"] == 1
                assert cal_started["data"]["target_per_gesture"] == 5

                await client_new.send(json.dumps({
                    "type": "calibration_frame",
                    "payload": {"image": _make_jpeg_base64()},
                }))
                cal_frame_state = json.loads(await client_new.recv())
                assert cal_frame_state["type"] == "calibration_state"
                assert cal_frame_state["data"]["hand_present"] is False

                await client_new.send(json.dumps({"type": "pause_calibration", "payload": {}}))
                assert json.loads(await client_new.recv())["data"]["status"] == "paused"

                await client_new.send(json.dumps({"type": "resume_calibration", "payload": {}}))
                assert json.loads(await client_new.recv())["data"]["status"] == "collecting"

                await client_new.send(json.dumps({"type": "retry_calibration_gesture", "payload": {}}))
                assert json.loads(await client_new.recv())["data"]["current_count"] == 0

                await client_new.send(json.dumps({"type": "cancel_calibration", "payload": {}}))
                assert json.loads(await client_new.recv())["type"] == "calibration_cancelled"

                # HTTP still blocks access to player models and datasets!
                for forbidden in (
                    "/ai_engine/models/players/alice/model.pkl",
                    "/ai_engine/models/players/alice/metadata.json",
                    "/dataset/players/alice/hand_gestures.csv",
                ):
                    code, _ = await asyncio.to_thread(_http_request, port, "GET", forbidden)
                    assert code == 404

                # Stop Alice's game cleanly and confirm shared predictor is still loaded.
                await client_alice.send(json.dumps({"type": "stop_game", "payload": {}}))
                assert json.loads(await client_alice.recv())["type"] == "game_stopped"
                assert server.shared_predictor.is_loaded()
                assert server.shared_predictor.player_id is None
        finally:
            await server.stop()

    asyncio.run(run())


def test_vision_game_bridge_loads_player_model(tmp_path):
    manager = PlayerModelManager(models_root=tmp_path / "m", datasets_root=tmp_path / "d")
    csv_path = _write_synthetic_dataset(tmp_path / "d" / "maya" / "hand_gestures.csv", per_class=14)
    AdaptiveModelTrainer(player_model_manager=manager).train_and_select(
        player_id="maya",
        dataset_path=csv_path,
        player_name="Maya",
        candidate_names=["KNN (k=5, distance)"],
        min_samples_per_class=10,
    )
    bridge = VisionGameBridge(
        use_local_camera=False,
        player_id="maya",
        player_model_manager=manager,
    )
    try:
        info = bridge.start_game(toss_choice="odd", decision="bowl")
        assert info["model_info"]["type"] == "personalized"
        assert info["model_info"]["player_id"] == "maya"
    finally:
        bridge.close()
