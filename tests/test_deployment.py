import asyncio
import base64
import http.client
import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import cv2
import joblib
import numpy as np
import pytest
import websockets

from ai_engine.machine_learning.gesture_predictor import (
    DEFAULT_IMPUTER_PATH,
    DEFAULT_IQR_CONFIG_PATH,
    DEFAULT_MODEL_PATH,
    DEFAULT_SCALER_PATH,
    GesturePredictor
)
from ai_engine.vision.vision_pipeline import VisionPipeline
from communication.server import (
    GameServer,
    HeadSupportingServerConnection,
    decode_camera_frame,
    load_server_config
)
from communication.vision_game_bridge import VisionGameBridge


def _make_jpeg_base64(width=64, height=48, color=(40, 120, 200), data_url=False):
    image = np.full((height, width, 3), color, dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    assert ok
    b64 = base64.b64encode(encoded.tobytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}" if data_url else b64


def _http_request(port, method, path, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path, headers=headers or {})
        response = conn.getresponse()
        body = response.read()
        resp_headers = {k.lower(): v for k, v in response.getheaders()}
        return response.status, resp_headers, body
    finally:
        conn.close()


async def _start_ephemeral_server(**kwargs):
    server = GameServer(host="127.0.0.1", port=0, **kwargs)
    server.is_running = True
    await server.ensure_model_loaded()

    ws_server = await websockets.serve(
        server.websocket_manager.handle_client,
        server.host,
        server.port,
        process_request=server.process_request,
        create_connection=HeadSupportingServerConnection,
        max_size=2 * 1024 * 1024
    )
    server.websocket_manager.on_message = server.handle_message
    server.websocket_manager.on_disconnect = server.handle_disconnect
    server.websocket_manager.server = ws_server
    port = ws_server.sockets[0].getsockname()[1]
    return server, port


# ==================================================
# 1. REAL TRAINED MODEL LOADING (CWD-INDEPENDENT)
# ==================================================

def test_real_trained_models_load_from_any_cwd(tmp_path, monkeypatch):
    for p in (DEFAULT_MODEL_PATH, DEFAULT_SCALER_PATH, DEFAULT_IMPUTER_PATH, DEFAULT_IQR_CONFIG_PATH):
        assert Path(p).is_file(), f"Missing trained model artifact: {p}"

    monkeypatch.chdir(tmp_path)

    predictor = GesturePredictor()
    predictor.load_model()
    assert predictor.is_loaded()

    sample = np.zeros(68, dtype=np.float32)
    gesture, confidence = predictor.predict_with_confidence(sample)
    assert gesture in range(1, 12)
    assert 0.0 <= confidence <= 1.0

    iqr_config = joblib.load(DEFAULT_IQR_CONFIG_PATH)
    assert "lower_bounds" in iqr_config and "upper_bounds" in iqr_config
    predictor.close()


# ==================================================
# 2. ENV CONFIG PARSING
# ==================================================

def test_load_server_config_defaults(monkeypatch):
    for key in (
        "ENVIRONMENT", "HOST", "PORT", "CAMERA_MODE",
        "ALLOWED_ORIGINS", "FRONTEND_URL", "MAX_SESSIONS", "MAX_VISION_WORKERS"
    ):
        monkeypatch.delenv(key, raising=False)

    cfg = load_server_config()
    assert cfg["host"] == "0.0.0.0"
    assert cfg["port"] == 8765
    assert cfg["camera_mode"] == "remote"
    assert cfg["environment"] == "development"


def test_load_server_config_production_overrides(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("PORT", "10000")
    monkeypatch.setenv("CAMERA_MODE", "remote")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://pinky-hit.vercel.app/, https://preview.vercel.app")

    cfg = load_server_config()
    assert cfg["environment"] == "production"
    assert cfg["port"] == 10000
    assert cfg["allowed_origins"] == [
        "https://pinky-hit.vercel.app",
        "https://preview.vercel.app"
    ]


# ==================================================
# 3. FRAME DECODING & VALIDATION
# ==================================================

def test_decode_camera_frame_accepts_raw_and_data_url():
    raw = decode_camera_frame({"image": _make_jpeg_base64(80, 60, data_url=False)})
    data_url = decode_camera_frame({"image": _make_jpeg_base64(80, 60, data_url=True)})
    assert raw.shape == (60, 80, 3)
    assert data_url.shape == (60, 80, 3)


@pytest.mark.parametrize("payload", [
    {},
    {"image": ""},
    {"image": 12345},
    {"image": "not-valid-base64!!!"},
    {"image": "data:text/html;base64,PGh0bWw+"},
    {"image": base64.b64encode(b"not-an-image").decode("ascii")},
])
def test_decode_camera_frame_rejects_invalid_inputs(payload):
    with pytest.raises(ValueError):
        decode_camera_frame(payload)


def test_decode_camera_frame_rejects_oversized_bytes():
    huge = base64.b64encode(b"\xff" * 40000).decode("ascii")
    with pytest.raises(ValueError, match="maximum allowed size|size is invalid"):
        decode_camera_frame({"image": huge}, max_bytes=20000)


def test_decode_camera_frame_rejects_oversized_dimensions():
    encoded = _make_jpeg_base64(400, 300)
    with pytest.raises(ValueError, match="dimensions"):
        decode_camera_frame({"image": encoded}, max_dimension=200)


# ==================================================
# 4. REMOTE BRIDGE NEVER OPENS LOCAL WEBCAM
# ==================================================

def test_remote_bridge_never_calls_videocapture():
    predictor = GesturePredictor()
    predictor.load_model()

    with patch("ai_engine.camera.camera_manager.cv2.VideoCapture") as mock_cap:
        bridge = VisionGameBridge(
            difficulty="medium",
            total_overs=2,
            max_wickets=5,
            use_local_camera=False,
            gesture_predictor=predictor
        )
        start_info = bridge.start_game(toss_choice="even", decision="bat")
        assert start_info["camera_mode"] == "remote"

        blank_frame = np.zeros((240, 320, 3), dtype=np.uint8)
        event, tracking = bridge.process_external_frame(blank_frame)
        assert event is None
        assert tracking["hand_present"] is False
        assert tracking["phase"] == "TOSS"
        assert tracking["required_frames"] == 10

        bridge.close()
        mock_cap.assert_not_called()

    # Shared predictor remains loaded after session bridge closes.
    assert predictor.is_loaded()
    predictor.close()


def test_vision_pipeline_process_image_returns_tracking_state():
    predictor = GesturePredictor()
    predictor.load_model()
    pipeline = VisionPipeline(gesture_predictor=predictor)
    try:
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        out_frame, prediction = pipeline.process_image(frame, draw=False)
        assert out_frame is not None
        assert prediction is None
        state = pipeline.get_tracking_state()
        assert state["hand_present"] is False
        assert state["stable_frames"] == 0
        assert state["required_frames"] == 10
    finally:
        pipeline.close()
    assert predictor.is_loaded()
    predictor.close()


# ==================================================
# 5. HTTP HEALTH CHECK, CORS, SECURITY (REAL SOCKET)
# ==================================================

def test_health_endpoint_cors_and_no_file_exposure():
    async def run():
        server, port = await _start_ephemeral_server(
            environment="production",
            allowed_origins=["https://pinky-hit.vercel.app"]
        )
        try:
            status, headers, body = await asyncio.to_thread(
                _http_request,
                port,
                "GET",
                "/health",
                {"Origin": "https://pinky-hit.vercel.app"}
            )
            assert status == 200
            data = json.loads(body.decode("utf-8"))
            assert data["status"] == "ok"
            assert data["model_loaded"] is True
            assert data["camera_mode"] == "remote"
            assert headers.get("access-control-allow-origin") == "https://pinky-hit.vercel.app"

            # Disallowed origin does not receive CORS allow header.
            status_other, headers_other, _ = await asyncio.to_thread(
                _http_request,
                port,
                "GET",
                "/health",
                {"Origin": "https://evil.example"}
            )
            assert status_other == 200
            assert "access-control-allow-origin" not in headers_other

            # Root path health check works too.
            root_status, _, _ = await asyncio.to_thread(_http_request, port, "GET", "/")
            assert root_status == 200

            # HTTP HEAD probes (used by Render port detection) return empty 200/404 cleanly.
            for head_path in ("/", "/health", "/healthz"):
                h_status, _, h_body = await asyncio.to_thread(_http_request, port, "HEAD", head_path)
                assert h_status == 200, f"Expected 200 for HEAD {head_path}, got {h_status}"
                assert h_body == b""
            h_nf_status, _, h_nf_body = await asyncio.to_thread(
                _http_request, port, "HEAD", "/ai_engine/models/knn_model.pkl"
            )
            assert h_nf_status == 404
            assert h_nf_body == b""

            # Models & datasets must NEVER be served over HTTP.
            for forbidden_path in (
                "/backend/ai_engine/models/knn_model.pkl",
                "/ai_engine/models/knn_model.pkl",
                "/dataset/raw/hand_gestures.csv",
                "/.env"
            ):
                nf_status, _, _ = await asyncio.to_thread(
                    _http_request, port, "GET", forbidden_path
                )
                assert nf_status == 404, f"Expected 404 for {forbidden_path}, got {nf_status}"
        finally:
            await server.stop()

    asyncio.run(run())


# ==================================================
# 6. LIVE WEBSOCKET, ORIGIN CHECK & MULTI-SESSION ISOLATION
# ==================================================

def test_live_websocket_origin_rejection_and_independent_sessions():
    async def run():
        server, port = await _start_ephemeral_server(
            environment="production",
            allowed_origins=["https://pinky-hit.vercel.app"]
        )
        ws_url = f"ws://127.0.0.1:{port}/ws"
        try:
            # Disallowed browser origin must be rejected with HTTP 403.
            with pytest.raises(Exception) as exc_info:
                async with websockets.connect(
                    ws_url, origin="https://evil.example"
                ):
                    pass
            assert "403" in str(exc_info.value)

            # Two concurrent allowed clients get completely isolated game sessions.
            async with websockets.connect(
                ws_url, origin="https://pinky-hit.vercel.app"
            ) as client_a, websockets.connect(
                ws_url, origin="https://pinky-hit.vercel.app"
            ) as client_b:
                # Ping/pong works.
                await client_a.send(json.dumps({"type": "ping", "payload": {"timestamp": 42}}))
                pong = json.loads(await client_a.recv())
                assert pong == {"type": "pong", "timestamp": 42}

                # Start game ONLY for client A.
                await client_a.send(json.dumps({
                    "type": "start_game",
                    "payload": {
                        "difficulty": "easy",
                        "total_overs": 2,
                        "max_wickets": 3,
                        "toss_choice": "even",
                        "decision": "bat"
                    }
                }))
                started_a = json.loads(await client_a.recv())
                assert started_a["type"] == "game_started"
                assert started_a["data"]["camera_mode"] == "remote"

                # Client B must still be NOT_STARTED (no cross-session leakage!).
                await client_b.send(json.dumps({"type": "get_status", "payload": {}}))
                status_b = json.loads(await client_b.recv())
                assert status_b["type"] == "game_status"
                assert status_b["data"]["phase"] == "NOT_STARTED"

                # Client A sends a browser JPEG frame and receives gesture_state back.
                await client_a.send(json.dumps({
                    "type": "camera_frame",
                    "payload": {"image": _make_jpeg_base64(160, 120)}
                }))
                gesture_msg = json.loads(await client_a.recv())
                assert gesture_msg["type"] == "gesture_state"
                assert gesture_msg["data"]["hand_present"] is False
                assert gesture_msg["data"]["phase"] == "TOSS"

                # Client A can start status query and see TOSS.
                await client_a.send(json.dumps({"type": "get_status", "payload": {}}))
                status_a = json.loads(await client_a.recv())
                assert status_a["data"]["phase"] == "TOSS"

                # Now Client B independently starts a HARD match.
                await client_b.send(json.dumps({
                    "type": "start_game",
                    "payload": {
                        "difficulty": "hard",
                        "total_overs": 5,
                        "max_wickets": 10,
                        "toss_choice": "odd",
                        "decision": "bowl"
                    }
                }))
                started_b = json.loads(await client_b.recv())
                assert started_b["type"] == "game_started"
                assert started_b["data"]["session_id"] != started_a["data"]["session_id"]

                # Stopping client A must NOT stop client B.
                await client_a.send(json.dumps({"type": "stop_game", "payload": {}}))
                stopped_a = json.loads(await client_a.recv())
                assert stopped_a["type"] == "game_stopped"

                await client_b.send(json.dumps({"type": "get_status", "payload": {}}))
                status_b_after = json.loads(await client_b.recv())
                assert status_b_after["data"]["phase"] == "TOSS"

                # Invalid camera frame returns sanitized error to sender only.
                await client_b.send(json.dumps({
                    "type": "camera_frame",
                    "payload": {"image": "!!!corrupt!!!"}
                }))
                err_b = json.loads(await client_b.recv())
                assert err_b["type"] == "error"
                assert err_b["code"] == "INVALID_FRAME"
        finally:
            await server.stop()

    asyncio.run(run())


# ==================================================
# 7. ERROR SANITIZATION
# ==================================================

def test_internal_error_message_not_leaked():
    async def run():
        server = GameServer(host="127.0.0.1", port=0)
        ws = MagicMock()
        sent = []

        async def _capture(client, msg):
            sent.append(msg)

        server.websocket_manager.send_to_client = _capture
        try:
            with patch.object(
                server,
                "send_status",
                side_effect=RuntimeError("SECRET_INTERNAL_STACK_PATH")
            ):
                await server.handle_message(ws, {"type": "get_status", "payload": {}})
        finally:
            await server.stop()

        assert len(sent) == 1
        assert sent[0]["type"] == "error"
        assert "SECRET_INTERNAL_STACK_PATH" not in sent[0]["message"]
        assert sent[0]["message"] == "An internal server error occurred."

    asyncio.run(run())
