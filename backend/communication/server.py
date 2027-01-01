import asyncio
import base64
import binascii
import json
import os
import re
import signal
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import cv2
import numpy as np
from websockets.asyncio.server import ServerConnection
from websockets.datastructures import Headers
from websockets.http11 import Response


class HeadSupportingServerConnection(ServerConnection):
    """Allow HTTP HEAD health/port probes (e.g. Render) on the websockets server."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._head_checked = False
        self._is_head_request = False
        self._head_prefix_buf = bytearray()

    def data_received(self, data):
        if not self._head_checked:
            self._head_prefix_buf.extend(data)
            if len(self._head_prefix_buf) < 5:
                if b"HEAD ".startswith(bytes(self._head_prefix_buf)):
                    return
                self._head_checked = True
                buffered = bytes(self._head_prefix_buf)
                self._head_prefix_buf.clear()
                super().data_received(buffered)
                return

            self._head_checked = True
            buffered = bytes(self._head_prefix_buf)
            self._head_prefix_buf.clear()
            if buffered.startswith(b"HEAD "):
                self._is_head_request = True
                buffered = b"GET " + buffered[5:]
            super().data_received(buffered)
            return

        super().data_received(data)

from ai_engine.machine_learning.adaptive_trainer import AdaptiveModelTrainer
from ai_engine.machine_learning.calibration_manager import DEFAULT_SAMPLES_PER_GESTURE
from ai_engine.machine_learning.gesture_predictor import GesturePredictor
from ai_engine.machine_learning.player_model_manager import (
    PlayerModelManager,
    sanitize_player_id,
    validate_player_id,
)
from ai_engine.vision.vision_pipeline import MODE_CALIBRATION, VisionPipeline
from communication.vision_game_bridge import VisionGameBridge
from communication.websocket_manager import WebSocketManager


_DATA_URL_RE = re.compile(
    r"^data:image/(?:jpeg|jpg|png|webp);base64,",
    re.IGNORECASE
)
_LOCAL_ORIGIN_RE = re.compile(
    r"^https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$",
    re.IGNORECASE
)


def _normalize_origin(origin):
    return origin.strip().rstrip("/")


def _compile_origin_patterns(origins):
    exact = set()
    patterns = []
    for raw in origins:
        cleaned = _normalize_origin(raw)
        if not cleaned:
            continue
        if cleaned == "*":
            print("WARNING: Ignoring wildcard '*' in ALLOWED_ORIGINS; specify exact origins.")
            continue
        if "*" in cleaned:
            escaped = re.escape(cleaned).replace(r"\*", r"[a-zA-Z0-9-]+")
            patterns.append(re.compile(f"^{escaped}$", re.IGNORECASE))
        else:
            exact.add(cleaned.lower())
    return exact, patterns


def _parse_positive_int(name, default, minimum=1, maximum=None):
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip())
    except ValueError as error:
        raise ValueError(f"{name} must be an integer.") from error
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}.")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be <= {maximum}.")
    return value


def load_server_config():
    environment = os.getenv("ENVIRONMENT", "development").strip().lower()
    if environment not in ("development", "production", "test"):
        environment = "development"

    host = os.getenv("HOST", "0.0.0.0").strip() or "0.0.0.0"
    port = _parse_positive_int("PORT", 8765, minimum=1, maximum=65535)

    camera_mode = os.getenv("CAMERA_MODE", "remote").strip().lower()
    if camera_mode not in ("remote", "local"):
        raise ValueError("CAMERA_MODE must be 'remote' or 'local'.")

    raw_origins = []
    env_allowed = os.getenv("ALLOWED_ORIGINS", "")
    if env_allowed.strip():
        raw_origins.extend(env_allowed.split(","))
    frontend_url = os.getenv("FRONTEND_URL", "")
    if frontend_url.strip():
        raw_origins.append(frontend_url)

    return {
        "environment": environment,
        "host": host,
        "port": port,
        "camera_mode": camera_mode,
        "allowed_origins": [_normalize_origin(o) for o in raw_origins if o.strip()],
        "max_sessions": _parse_positive_int("MAX_SESSIONS", 6, minimum=1, maximum=100),
        "max_vision_workers": _parse_positive_int("MAX_VISION_WORKERS", 2, minimum=1, maximum=16),
        "max_frame_bytes": _parse_positive_int(
            "MAX_FRAME_BYTES", 512 * 1024, minimum=16 * 1024, maximum=2 * 1024 * 1024
        ),
        "max_frame_dimension": _parse_positive_int(
            "MAX_FRAME_DIMENSION", 1280, minimum=160, maximum=2560
        )
    }


def decode_camera_frame(payload, max_bytes=512 * 1024, max_dimension=1280):
    """Validate and decode a base64-encoded browser camera frame into a BGR image."""
    raw_image = payload.get("image")
    if not isinstance(raw_image, str) or not raw_image.strip():
        raise ValueError("Camera frame must include a non-empty base64 'image' string.")

    encoded = raw_image.strip()
    if encoded.startswith("data:"):
        if not _DATA_URL_RE.match(encoded):
            raise ValueError("Unsupported image data URL format.")
        encoded = encoded.split(",", 1)[1]

    # Fast size check prior to base64 decoding.
    max_encoded_len = ((max_bytes + 2) // 3) * 4 + 16
    if len(encoded) > max_encoded_len:
        raise ValueError("Camera frame exceeds maximum allowed size.")

    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("Camera frame contains invalid base64 data.") from error

    if not image_bytes or len(image_bytes) > max_bytes:
        raise ValueError("Camera frame size is invalid.")

    np_buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(np_buffer, cv2.IMREAD_COLOR)

    if frame is None or frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError("Unable to decode camera frame image.")

    height, width = frame.shape[:2]
    if width < 16 or height < 16 or width > max_dimension or height > max_dimension:
        raise ValueError("Camera frame dimensions are out of allowed bounds.")

    return frame


@dataclass
class ClientSession:
    session_id: str
    websocket: object = None
    bridge: object = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    game_task: object = None
    stop_event: asyncio.Event = field(default_factory=asyncio.Event)
    processing_frame: bool = False
    last_frame_at: float = 0.0
    last_camera_send: float = 0.0
    last_invalid_frame_notice: float = 0.0
    player_id: object = None
    player_name: object = None
    calibration_pipeline: object = None
    calibration_task: object = None
    processing_calibration_frame: bool = False
    last_calibration_frame_at: float = 0.0
    calibration_cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    created_at: float = field(default_factory=time.monotonic)


class GameServer:

    def __init__(
        self,
        host="0.0.0.0",
        port=8765,
        camera_mode="remote",
        allowed_origins=None,
        environment="development",
        max_sessions=6,
        max_vision_workers=2,
        max_frame_bytes=512 * 1024,
        max_frame_dimension=1280,
        player_model_manager=None,
        trainer=None,
        min_calibration_frame_interval=0.03,
        calibration_transition_seconds=2.5,
        default_samples_per_gesture=DEFAULT_SAMPLES_PER_GESTURE
    ):
        if camera_mode not in ("remote", "local"):
            raise ValueError("camera_mode must be 'remote' or 'local'.")

        self.host = host
        self.port = port
        self.camera_mode = camera_mode
        self.environment = environment
        self.max_sessions = max_sessions
        self.max_frame_bytes = max_frame_bytes
        self.max_frame_dimension = max_frame_dimension

        self._exact_origins, self._origin_patterns = _compile_origin_patterns(
            allowed_origins or []
        )
        self._has_explicit_origins = bool(self._exact_origins or self._origin_patterns)

        if self.environment == "production" and not self._has_explicit_origins:
            print(
                "WARNING: ALLOWED_ORIGINS is not configured in production mode. "
                "Browser WebSocket origins will be rejected until ALLOWED_ORIGINS is set."
            )

        self.websocket_manager = WebSocketManager()
        self.sessions = {}
        self._default_session = ClientSession(session_id="default")
        self.is_running = False
        self._stopping = False
        self.shared_predictor = None
        self._predictor_lock = asyncio.Lock()

        self.player_model_manager = (
            player_model_manager
            if player_model_manager is not None
            else PlayerModelManager()
        )
        self.trainer = (
            trainer
            if trainer is not None
            else AdaptiveModelTrainer(player_model_manager=self.player_model_manager)
        )
        self.min_calibration_frame_interval = float(min_calibration_frame_interval)
        self.calibration_transition_seconds = float(calibration_transition_seconds)
        self.default_samples_per_gesture = int(default_samples_per_gesture)

        self.camera_executor = ThreadPoolExecutor(
            max_workers=max_vision_workers,
            thread_name_prefix="PinkyVision"
        )
        self.camera_stream_fps = 8
        self.jpeg_quality = 65
        self.min_frame_interval = 0.05  # <= 20 FPS per client

    # -----------------------------------------
    # COMPATIBILITY PROPERTIES (SINGLE-SESSION HELPERS)
    # -----------------------------------------

    @property
    def bridge(self):
        return self._default_session.bridge

    @bridge.setter
    def bridge(self, value):
        self._default_session.bridge = value

    @property
    def game_task(self):
        return self._default_session.game_task

    @game_task.setter
    def game_task(self, value):
        self._default_session.game_task = value

    @property
    def stop_event(self):
        return self._default_session.stop_event

    # -----------------------------------------
    # ORIGIN / CORS VALIDATION
    # -----------------------------------------

    def is_origin_allowed(self, origin):
        if origin is None or origin == "":
            # Non-browser clients (health checkers, CLI tools, Python tests).
            return True

        normalized = _normalize_origin(origin)
        lowered = normalized.lower()

        if lowered in self._exact_origins:
            return True

        for pattern in self._origin_patterns:
            if pattern.match(normalized):
                return True

        if self.environment != "production":
            if _LOCAL_ORIGIN_RE.match(normalized):
                return True
            if lowered == "null":
                return True

        return False

    def _cors_headers(self, origin):
        headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff")
        ]
        if origin and self.is_origin_allowed(origin):
            headers.append(("Access-Control-Allow-Origin", _normalize_origin(origin)))
            headers.append(("Access-Control-Allow-Methods", "GET"))
            headers.append(("Vary", "Origin"))
        return headers

    def _http_response(self, status_code, reason, payload, origin=None, include_body=True):
        body = json.dumps(payload).encode("utf-8") if include_body else b""
        headers = Headers(self._cors_headers(origin))
        headers["Content-Length"] = str(len(body))
        return Response(status_code, reason, headers, body)

    def _is_websocket_upgrade(self, request):
        connection_values = request.headers.get_all("Connection")
        upgrade_values = request.headers.get_all("Upgrade")
        has_conn_upgrade = any(
            "upgrade" in token.strip().lower()
            for value in connection_values
            for token in value.split(",")
        )
        has_ws_upgrade = any(
            value.strip().lower() == "websocket"
            for value in upgrade_values
        )
        return has_conn_upgrade and has_ws_upgrade

    def get_health_payload(self):
        active_games = sum(
            1 for session in self.sessions.values()
            if session.bridge is not None
        )
        if self._default_session.bridge is not None:
            active_games += 1
        model_loaded = (
            self.shared_predictor is not None
            and self.shared_predictor.is_loaded()
        )
        return {
            "status": "ok",
            "service": "pinky-hit-backend",
            "environment": self.environment,
            "camera_mode": self.camera_mode,
            "model_loaded": model_loaded,
            "active_sessions": len(self.sessions),
            "active_games": active_games,
            "max_sessions": self.max_sessions
        }

    async def process_request(self, connection, request):
        """Handle HTTP health checks, CORS, origin validation, and block arbitrary paths."""
        path = urlsplit(request.path).path or "/"
        origin = request.headers.get("Origin")

        # Handle non-WebSocket HTTP GET/HEAD requests (e.g. Render port & health probes).
        is_head = bool(getattr(connection, "_is_head_request", False))
        if is_head or not self._is_websocket_upgrade(request):
            if path in ("/health", "/healthz", "/"):
                return self._http_response(
                    200, "OK", self.get_health_payload(),
                    origin=origin, include_body=not is_head
                )

            # Never expose models, datasets, or internal files over HTTP.
            return self._http_response(
                404, "Not Found", {"error": "Not found."},
                origin=origin, include_body=not is_head
            )

        # WebSocket upgrade requests: only allow "/" and "/ws".
        if path not in ("/", "/ws"):
            return self._http_response(
                404, "Not Found", {"error": "WebSocket endpoint not found."}, origin=None
            )

        if origin and not self.is_origin_allowed(origin):
            print(f"Rejected WebSocket connection from disallowed origin: {origin}")
            return self._http_response(
                403, "Forbidden", {"error": "Origin not allowed."}, origin=None
            )

        if len(self.sessions) >= self.max_sessions:
            return self._http_response(
                503,
                "Service Unavailable",
                {"error": "Server is at capacity. Please try again shortly."},
                origin=origin
            )

        return None

    # -----------------------------------------
    # MODEL & EXECUTOR HELPERS
    # -----------------------------------------

    async def run_camera_task(self, function, *args, **kwargs):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            self.camera_executor,
            lambda: function(*args, **kwargs)
        )

    async def ensure_model_loaded(self):
        async with self._predictor_lock:
            if self.shared_predictor is not None and self.shared_predictor.is_loaded():
                return self.shared_predictor

            def _load():
                predictor = GesturePredictor()
                predictor.load_model()
                return predictor

            self.shared_predictor = await self.run_camera_task(_load)
            print("Shared KNN gesture model loaded successfully.")
            return self.shared_predictor

    # -----------------------------------------
    # SESSION HELPERS
    # -----------------------------------------

    def _get_session(self, websocket):
        if websocket is None:
            return self._default_session
        session = self.sessions.get(websocket)
        if session is None:
            session = ClientSession(
                session_id=uuid.uuid4().hex[:12],
                websocket=websocket
            )
            self.sessions[websocket] = session
        return session

    async def _send_session(self, session, message):
        if session.websocket is not None:
            await self.websocket_manager.send_to_client(session.websocket, message)
        else:
            await self.websocket_manager.broadcast(message)

    async def handle_disconnect(self, websocket):
        session = self.sessions.pop(websocket, None)
        if session is None:
            return
        await self._cleanup_session(session)

    async def _cleanup_calibration(self, session):
        session.calibration_cancel_event.set()
        cal_task = session.calibration_task
        if cal_task is not None and cal_task is not asyncio.current_task():
            try:
                await cal_task
            except Exception as error:
                print(f"Session {session.session_id} calibration task cleanup error:", repr(error))
            if session.calibration_task is cal_task:
                session.calibration_task = None
        if session.calibration_pipeline is not None:
            cal_pipeline = session.calibration_pipeline
            session.calibration_pipeline = None
            try:
                await self.run_camera_task(cal_pipeline.close)
            except Exception as error:
                print(f"Session {session.session_id} calibration cleanup error:", repr(error))
        session.processing_calibration_frame = False

    async def _cleanup_session(self, session):
        async with session.lock:
            session.stop_event.set()
            game_task = session.game_task
            if game_task is not None and game_task is not asyncio.current_task():
                try:
                    await game_task
                except Exception as error:
                    print(f"Session {session.session_id} task cleanup error:", repr(error))
                if session.game_task is game_task:
                    session.game_task = None
            if session.bridge is not None:
                bridge = session.bridge
                session.bridge = None
                try:
                    await self.run_camera_task(bridge.close)
                except Exception as error:
                    print(f"Session {session.session_id} bridge cleanup error:", repr(error))
            session.processing_frame = False
            await self._cleanup_calibration(session)

    # -----------------------------------------
    # SERVER LIFECYCLE
    # -----------------------------------------

    async def start(self):
        self.is_running = True
        print("Starting Pinky Hit Hand Cricket AI Server...")
        try:
            try:
                await self.ensure_model_loaded()
            except Exception as error:
                print("WARNING: Model preload failed (will retry on game start):", repr(error))

            await self.websocket_manager.start_server(
                host=self.host,
                port=self.port,
                on_message=self.handle_message,
                on_disconnect=self.handle_disconnect,
                process_request=self.process_request,
                create_connection=HeadSupportingServerConnection,
                max_size=2 * 1024 * 1024,
                ping_interval=20,
                ping_timeout=20
            )
        finally:
            self.is_running = False

    # -----------------------------------------
    # MESSAGE ROUTER
    # -----------------------------------------

    async def handle_message(self, websocket, data):
        message_type = data.get("type")
        payload = data.get("payload", {})
        if not isinstance(payload, dict):
            await self.websocket_manager.send_to_client(
                websocket,
                {"type": "error", "message": "Payload must be a JSON object."}
            )
            return

        if message_type == "ping":
            await self.websocket_manager.send_to_client(
                websocket,
                {"type": "pong", "timestamp": payload.get("timestamp")}
            )
            return

        try:
            if message_type == "start_game":
                await self.start_game(payload, websocket=websocket)
            elif message_type == "camera_frame":
                await self.handle_camera_frame(payload, websocket=websocket)
            elif message_type == "stop_game":
                await self.stop_game(websocket=websocket)
            elif message_type == "get_status":
                await self.send_status(websocket)
            elif message_type == "get_scoreboard":
                await self.send_scoreboard(websocket)
            elif message_type == "check_player_model":
                await self.check_player_model(payload, websocket=websocket)
            elif message_type == "start_calibration":
                await self.start_calibration(payload, websocket=websocket)
            elif message_type == "calibration_frame":
                await self.handle_calibration_frame(payload, websocket=websocket)
            elif message_type == "pause_calibration":
                await self.control_calibration("pause", websocket=websocket)
            elif message_type == "resume_calibration":
                await self.control_calibration("resume", websocket=websocket)
            elif message_type == "skip_calibration_transition":
                await self.control_calibration("skip_transition", websocket=websocket)
            elif message_type == "retry_calibration_gesture":
                await self.control_calibration("retry", websocket=websocket)
            elif message_type == "cancel_calibration":
                await self.cancel_calibration(websocket=websocket)
            else:
                await self.websocket_manager.send_to_client(
                    websocket,
                    {"type": "error", "message": "Unknown command."}
                )
        except ValueError as error:
            await self.websocket_manager.send_to_client(
                websocket,
                {"type": "error", "message": str(error)}
            )
        except Exception as error:
            print("Message handling error:", repr(error))
            await self.websocket_manager.send_to_client(
                websocket,
                {"type": "error", "message": "An internal server error occurred."}
            )

    # -----------------------------------------
    # PLAYER MODEL & ADAPTIVE CALIBRATION
    # -----------------------------------------

    @staticmethod
    def _resolve_player_identity(payload):
        raw_id = payload.get("player_id")
        raw_name = payload.get("player_name")
        if isinstance(raw_id, str) and raw_id.strip():
            player_id = validate_player_id(raw_id)
            player_name = (
                raw_name.strip()[:48]
                if isinstance(raw_name, str) and raw_name.strip()
                else player_id
            )
            return player_id, player_name
        if isinstance(raw_name, str) and raw_name.strip():
            player_id = sanitize_player_id(raw_name)
            return player_id, raw_name.strip()[:48]
        raise ValueError("Please provide a valid player name or player ID.")

    async def check_player_model(self, payload, websocket=None):
        session = self._get_session(websocket)
        player_id, player_name = self._resolve_player_identity(payload)
        info = await self.run_camera_task(
            self.player_model_manager.get_player_info,
            player_id
        )
        info["player_name"] = (
            info["model_info"].get("player_name", player_name)
            if info.get("model_info")
            else player_name
        )
        session.player_id = player_id
        session.player_name = info["player_name"]
        await self._send_session(
            session,
            {
                "type": "player_model_status",
                "data": info
            }
        )

    def _create_calibration_pipeline(self):
        pipeline = VisionPipeline(
            mode=MODE_CALIBRATION,
            player_model_manager=self.player_model_manager,
            trainer=self.trainer
        )
        pipeline.calibration_manager.transition_seconds = self.calibration_transition_seconds
        return pipeline

    async def start_calibration(self, payload, websocket=None):
        session = self._get_session(websocket)
        async with session.lock:
            if self.camera_mode == "local":
                await self._send_session(
                    session,
                    {
                        "type": "error",
                        "message": "Browser calibration requires CAMERA_MODE=remote."
                    }
                )
                return

            if session.bridge is not None:
                await self._send_session(
                    session,
                    {
                        "type": "error",
                        "message": "Stop the active match before starting calibration."
                    }
                )
                return

            if session.calibration_task is not None:
                await self._send_session(
                    session,
                    {
                        "type": "error",
                        "message": "KNN model training is already in progress."
                    }
                )
                return

            player_id, player_name = self._resolve_player_identity(payload)
            calibration_mode = payload.get("calibration_mode", "fresh")
            target_per_gesture = payload.get(
                "target_per_gesture",
                self.default_samples_per_gesture
            )
            target_gestures = payload.get("target_gestures")

            if session.calibration_pipeline is None:
                session.calibration_pipeline = await self.run_camera_task(
                    self._create_calibration_pipeline
                )

            state = await self.run_camera_task(
                session.calibration_pipeline.start_calibration,
                player_id=player_id,
                player_name=player_name,
                calibration_mode=calibration_mode,
                target_per_gesture=target_per_gesture,
                target_gestures=target_gestures
            )

            session.player_id = player_id
            session.player_name = player_name
            session.calibration_cancel_event.clear()
            session.processing_calibration_frame = False
            session.last_calibration_frame_at = 0.0

            await self._send_session(
                session,
                {
                    "type": "calibration_started",
                    "data": state
                }
            )

    async def handle_calibration_frame(self, payload, websocket=None):
        session = self._get_session(websocket)

        if self.camera_mode == "local":
            return

        pipeline = session.calibration_pipeline
        if (
            pipeline is None
            or session.calibration_cancel_event.is_set()
            or session.calibration_task is not None
        ):
            return

        now = time.monotonic()
        if (
            session.processing_calibration_frame
            or (now - session.last_calibration_frame_at < self.min_calibration_frame_interval)
        ):
            return

        try:
            frame = decode_camera_frame(
                payload,
                max_bytes=self.max_frame_bytes,
                max_dimension=self.max_frame_dimension
            )
        except ValueError as error:
            if now - session.last_invalid_frame_notice >= 2.0:
                session.last_invalid_frame_notice = now
                await self._send_session(
                    session,
                    {"type": "error", "code": "INVALID_FRAME", "message": str(error)}
                )
            return

        session.processing_calibration_frame = True
        session.last_calibration_frame_at = now
        try:
            _, state = await self.run_camera_task(
                pipeline.process_calibration_frame,
                frame,
                False
            )

            if (
                session.calibration_pipeline is not pipeline
                or session.calibration_cancel_event.is_set()
            ):
                return

            await self._send_session(
                session,
                {
                    "type": "calibration_state",
                    "data": state
                }
            )

            if state.get("ready_to_train") and session.calibration_task is None:
                session.calibration_task = asyncio.create_task(
                    self._train_session_model(
                        session=session,
                        pipeline=pipeline,
                        player_id=state.get("player_id") or session.player_id,
                        player_name=state.get("player_name") or session.player_name
                    )
                )
        except Exception as error:
            print(f"Calibration frame error (session {session.session_id}):", repr(error))
            if now - session.last_invalid_frame_notice >= 2.0:
                session.last_invalid_frame_notice = now
                await self._send_session(
                    session,
                    {
                        "type": "error",
                        "code": "CALIBRATION_FRAME_ERROR",
                        "message": "Unable to process calibration frame."
                    }
                )
        finally:
            session.processing_calibration_frame = False

    async def _train_session_model(self, session, pipeline, player_id, player_name):
        loop = asyncio.get_running_loop()

        def _on_progress(progress_payload):
            if session.calibration_cancel_event.is_set():
                return
            try:
                asyncio.run_coroutine_threadsafe(
                    self._send_session(
                        session,
                        {
                            "type": "calibration_training_progress",
                            "data": progress_payload
                        }
                    ),
                    loop
                )
            except RuntimeError:
                pass

        try:
            result = await self.run_camera_task(
                pipeline.train_player_model,
                player_id=player_id,
                player_name=player_name,
                progress_callback=_on_progress,
                load_after_training=False
            )
            if not session.calibration_cancel_event.is_set():
                player_info = await self.run_camera_task(
                    self.player_model_manager.get_player_info,
                    player_id
                )
                # Strip internal filesystem paths before sending over WebSocket.
                public_result = {
                    k: v for k, v in result.items()
                    if k != "artifact_paths"
                }
                public_result["player_info"] = player_info
                await self._send_session(
                    session,
                    {
                        "type": "calibration_completed",
                        "data": public_result
                    }
                )
        except ValueError as error:
            if not session.calibration_cancel_event.is_set():
                await self._send_session(
                    session,
                    {
                        "type": "calibration_error",
                        "message": str(error)
                    }
                )
        except Exception as error:
            print(f"Model training error (session {session.session_id}):", repr(error))
            if not session.calibration_cancel_event.is_set():
                await self._send_session(
                    session,
                    {
                        "type": "calibration_error",
                        "message": "KNN model training failed. Please retry calibration."
                    }
                )
        finally:
            if session.calibration_pipeline is pipeline:
                session.calibration_pipeline = None
                try:
                    await self.run_camera_task(pipeline.close)
                except Exception as cleanup_error:
                    print("Calibration pipeline cleanup error:", repr(cleanup_error))
            if session.calibration_task is asyncio.current_task():
                session.calibration_task = None

    async def control_calibration(self, action, websocket=None):
        session = self._get_session(websocket)
        pipeline = session.calibration_pipeline
        if pipeline is None:
            await self._send_session(
                session,
                {"type": "error", "message": "No active calibration session."}
            )
            return

        method_map = {
            "pause": pipeline.pause_calibration,
            "resume": pipeline.resume_calibration,
            "skip_transition": pipeline.skip_calibration_transition,
            "retry": pipeline.retry_calibration_gesture,
        }
        handler = method_map.get(action)
        if handler is None:
            raise ValueError("Unsupported calibration action.")

        state = await self.run_camera_task(handler)
        await self._send_session(
            session,
            {
                "type": "calibration_state",
                "data": state
            }
        )

    async def cancel_calibration(self, websocket=None):
        session = self._get_session(websocket)
        async with session.lock:
            if session.calibration_pipeline is not None:
                try:
                    await self.run_camera_task(session.calibration_pipeline.cancel_calibration)
                except Exception:
                    pass
            await self._cleanup_calibration(session)
        await self._send_session(
            session,
            {
                "type": "calibration_cancelled",
                "message": "Calibration cancelled."
            }
        )

    # -----------------------------------------
    # CONFIG VALIDATION
    # -----------------------------------------

    @staticmethod
    def validate_config(config):
        difficulty = config.get("difficulty", "medium")
        total_overs = config.get("total_overs", 5)
        max_wickets = config.get("max_wickets", 10)
        toss_choice = config.get("toss_choice", "even")
        decision = config.get("decision", "bat")
        raw_player_id = config.get("player_id")
        use_default_model = bool(config.get("use_default_model", False))

        if difficulty not in ("easy", "medium", "hard"):
            raise ValueError("Invalid difficulty.")
        if (not isinstance(total_overs, int) or isinstance(total_overs, bool)
                or not 1 <= total_overs <= 50):
            raise ValueError("Overs must be an integer between 1 and 50.")
        if (not isinstance(max_wickets, int) or isinstance(max_wickets, bool)
                or not 1 <= max_wickets <= 10):
            raise ValueError("Wickets must be between 1 and 10.")
        if toss_choice not in ("odd", "even"):
            raise ValueError("Toss choice must be odd or even.")
        if decision not in ("bat", "bowl"):
            raise ValueError("Decision must be bat or bowl.")

        player_id = None
        if isinstance(raw_player_id, str) and raw_player_id.strip():
            player_id = validate_player_id(raw_player_id)

        return {
            "difficulty": difficulty,
            "total_overs": total_overs,
            "max_wickets": max_wickets,
            "toss_choice": toss_choice,
            "decision": decision,
            "player_id": player_id,
            "use_default_model": use_default_model
        }

    # -----------------------------------------
    # START GAME (ISOLATED PER CLIENT SESSION)
    # -----------------------------------------

    def _create_bridge(self, config, use_local_camera, predictor, player_id=None):
        try:
            kwargs = {
                "difficulty": config["difficulty"],
                "total_overs": config["total_overs"],
                "max_wickets": config["max_wickets"],
                "use_local_camera": use_local_camera,
                "gesture_predictor": predictor,
            }
            if player_id is not None and predictor is None:
                kwargs["player_id"] = player_id
                kwargs["player_model_manager"] = self.player_model_manager
            return VisionGameBridge(**kwargs)
        except TypeError:
            # Compatibility for simplified test doubles mocking VisionGameBridge.
            return VisionGameBridge(
                difficulty=config["difficulty"],
                total_overs=config["total_overs"],
                max_wickets=config["max_wickets"]
            )

    async def start_game(self, config, websocket=None):
        session = self._get_session(websocket)
        async with session.lock:
            if session.bridge is not None:
                await self._send_session(
                    session,
                    {
                        "type": "error",
                        "message": "A game is already running."
                    }
                )
                return

            try:
                validated = self.validate_config(config)
                use_local_camera = self.camera_mode == "local"

                # Prevent multiple concurrent sessions from claiming the single local webcam.
                if use_local_camera and any(
                    other is not session and other.bridge is not None
                    for other in list(self.sessions.values()) + [self._default_session]
                ):
                    raise ValueError("Local server webcam is already in use by another session.")

                # Close any lingering calibration session cleanly before match start.
                if session.calibration_pipeline is not None:
                    await self._cleanup_calibration(session)

                requested_player_id = validated.get("player_id")
                use_default = validated.get("use_default_model", False)
                has_personal_model = (
                    bool(requested_player_id)
                    and not use_default
                    and self.player_model_manager.has_player_model(requested_player_id)
                )

                if has_personal_model:
                    # Dedicated predictor owned by this session's VisionPipeline;
                    # shared_predictor is never modified.
                    predictor = None
                    active_player_id = requested_player_id
                    session.player_id = requested_player_id
                else:
                    active_player_id = None
                    predictor = self.shared_predictor
                    if not use_local_camera and (predictor is None or not predictor.is_loaded()):
                        try:
                            predictor = await self.ensure_model_loaded()
                        except Exception:
                            predictor = None

                bridge = await self.run_camera_task(
                    self._create_bridge,
                    validated,
                    use_local_camera,
                    predictor,
                    active_player_id
                )
                session.bridge = bridge

                result = await self.run_camera_task(
                    bridge.start_game,
                    toss_choice=validated["toss_choice"],
                    decision=validated["decision"]
                )
                session.stop_event.clear()
                session.last_camera_send = 0.0
                session.last_frame_at = 0.0
                session.processing_frame = False

                if isinstance(result, dict):
                    result = {
                        **result,
                        "camera_mode": "local" if use_local_camera else "remote",
                        "session_id": session.session_id,
                        "player_id": requested_player_id,
                    }

                await self._send_session(
                    session,
                    {
                        "type": "game_started",
                        "data": result
                    }
                )

                if use_local_camera:
                    session.game_task = asyncio.create_task(self.game_loop(session, bridge))

            except ValueError as error:
                if session.bridge is not None:
                    bridge = session.bridge
                    session.bridge = None
                    try:
                        await self.run_camera_task(bridge.close)
                    except Exception as cleanup_error:
                        print("Cleanup error:", repr(cleanup_error))
                await self._send_session(
                    session,
                    {"type": "error", "message": str(error)}
                )
            except Exception as error:
                print(f"Game start error (session {session.session_id}):", repr(error))
                if session.bridge is not None:
                    bridge = session.bridge
                    session.bridge = None
                    try:
                        await self.run_camera_task(bridge.close)
                    except Exception as cleanup_error:
                        print("Cleanup error:", repr(cleanup_error))
                user_message = (
                    "Unable to access the local camera."
                    if self.camera_mode == "local"
                    else "Unable to start game session. Please try again."
                )
                await self._send_session(
                    session,
                    {"type": "error", "message": user_message}
                )

    # -----------------------------------------
    # PROCESS BROWSER-CAPTURED FRAME (REMOTE MODE)
    # -----------------------------------------

    async def handle_camera_frame(self, payload, websocket=None):
        session = self._get_session(websocket)

        if self.camera_mode == "local":
            await self._send_session(
                session,
                {"type": "error", "message": "Server is running in local webcam mode."}
            )
            return

        bridge = session.bridge
        if bridge is None or session.stop_event.is_set():
            return

        now = time.monotonic()
        if session.processing_frame or (now - session.last_frame_at < self.min_frame_interval):
            return

        try:
            frame = decode_camera_frame(
                payload,
                max_bytes=self.max_frame_bytes,
                max_dimension=self.max_frame_dimension
            )
        except ValueError as error:
            if now - session.last_invalid_frame_notice >= 2.0:
                session.last_invalid_frame_notice = now
                await self._send_session(
                    session,
                    {"type": "error", "code": "INVALID_FRAME", "message": str(error)}
                )
            return

        session.processing_frame = True
        session.last_frame_at = now
        try:
            event, tracking = await self.run_camera_task(
                bridge.process_external_frame,
                frame
            )

            # Ignore late result if session stopped/replaced while processing.
            if session.bridge is not bridge or session.stop_event.is_set():
                return

            if tracking is not None:
                await self._send_session(
                    session,
                    {
                        "type": "gesture_state",
                        "data": tracking
                    }
                )

            if event is not None:
                event_type = event.get("type", "game_update")
                scoreboard, status = await self.run_camera_task(
                    lambda: (bridge.get_scoreboard(), bridge.get_game_status())
                )
                await self._send_session(
                    session,
                    {
                        "type": event_type,
                        "data": event,
                        "scoreboard": scoreboard,
                        "status": status
                    }
                )
                if event_type == "MATCH_COMPLETED":
                    async with session.lock:
                        if session.bridge is bridge:
                            session.bridge = None
                            try:
                                await self.run_camera_task(bridge.close)
                            except Exception as cleanup_error:
                                print("Session bridge cleanup error:", repr(cleanup_error))
        except Exception as error:
            print(f"Frame processing error (session {session.session_id}):", repr(error))
            if now - session.last_invalid_frame_notice >= 2.0:
                session.last_invalid_frame_notice = now
                await self._send_session(
                    session,
                    {
                        "type": "error",
                        "code": "FRAME_ERROR",
                        "message": "Unable to process camera frame."
                    }
                )
        finally:
            session.processing_frame = False

    # -----------------------------------------
    # LOCAL WEBCAM STREAMING (DEV ONLY)
    # -----------------------------------------

    async def send_camera_frame(self, session, frame):
        """Send a throttled JPEG frame for local webcam mode only."""
        now = time.monotonic()
        interval = 1.0 / max(1, self.camera_stream_fps)
        if now - session.last_camera_send < interval:
            return
        session.last_camera_send = now

        if frame is None:
            return

        height, width = frame.shape[:2]
        max_width = 640
        if width > max_width:
            new_height = int(height * max_width / width)
            frame = cv2.resize(frame, (max_width, new_height), interpolation=cv2.INTER_AREA)

        ok, encoded = cv2.imencode(
            ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality]
        )
        if not ok:
            return

        payload = base64.b64encode(encoded.tobytes()).decode("ascii")
        await self._send_session(
            session,
            {
                "type": "camera_frame",
                "data": {
                    "image": payload,
                    "mime_type": "image/jpeg",
                    "timestamp": now
                }
            }
        )

    async def broadcast_camera_frame(self, frame):
        """Backward-compatible wrapper for local webcam mode."""
        await self.send_camera_frame(self._default_session, frame)

    async def game_loop(self, session, bridge):
        print(f"Local webcam game loop started (session {session.session_id}).")
        try:
            while (
                self.is_running
                and not session.stop_event.is_set()
                and session.bridge is bridge
            ):
                frame, result = await self.run_camera_task(bridge.process_game_frame)
                await self.send_camera_frame(session, frame)

                if result is not None:
                    event_type = result.get("type", "game_update")
                    scoreboard, status = await self.run_camera_task(
                        lambda: (bridge.get_scoreboard(), bridge.get_game_status())
                    )
                    await self._send_session(
                        session,
                        {
                            "type": event_type,
                            "data": result,
                            "scoreboard": scoreboard,
                            "status": status
                        }
                    )
                    if event_type == "MATCH_COMPLETED":
                        print(f"Match completed (session {session.session_id}).")
                        break

                await asyncio.sleep(0.01)
        except asyncio.CancelledError:
            print("Game loop cancellation requested.")
            raise
        except Exception as error:
            print(f"Game loop error (session {session.session_id}):", repr(error))
            await self._send_session(
                session,
                {"type": "error", "message": "A game loop error occurred."}
            )
        finally:
            if session.bridge is bridge:
                try:
                    await self.run_camera_task(bridge.close)
                except Exception as cleanup_error:
                    print("Camera cleanup error:", repr(cleanup_error))
                if session.bridge is bridge:
                    session.bridge = None
            if session.game_task is asyncio.current_task():
                session.game_task = None
            print(f"Local webcam game loop stopped (session {session.session_id}).")

    # -----------------------------------------
    # STATUS & SCOREBOARD (PER SESSION)
    # -----------------------------------------

    async def send_status(self, websocket):
        session = self._get_session(websocket)
        if session.bridge is None:
            status = {"phase": "NOT_STARTED"}
        else:
            status = await self.run_camera_task(session.bridge.get_game_status)
        await self.websocket_manager.send_to_client(
            websocket, {"type": "game_status", "data": status}
        )

    async def send_scoreboard(self, websocket):
        session = self._get_session(websocket)
        if session.bridge is None:
            scoreboard = {}
        else:
            scoreboard = await self.run_camera_task(session.bridge.get_scoreboard)
        await self.websocket_manager.send_to_client(
            websocket, {"type": "scoreboard", "data": scoreboard}
        )

    # -----------------------------------------
    # STOP GAME / STOP SERVER
    # -----------------------------------------

    async def stop_game(self, websocket=None):
        session = self._get_session(websocket)
        await self._cleanup_session(session)
        await self._send_session(
            session,
            {
                "type": "game_stopped",
                "message": "Game stopped successfully."
            }
        )

    async def stop(self):
        if self._stopping:
            return
        self._stopping = True
        self.is_running = False
        all_sessions = list(self.sessions.values())
        self.sessions.clear()
        for session in all_sessions:
            await self._cleanup_session(session)
        await self._cleanup_session(self._default_session)
        await self.websocket_manager.stop_server()
        if self.shared_predictor is not None:
            self.shared_predictor.close()
            self.shared_predictor = None
        self.camera_executor.shutdown(wait=True, cancel_futures=True)
        print("Pinky Hit Hand Cricket AI Server stopped.")


async def main():
    config = load_server_config()
    server = GameServer(
        host=config["host"],
        port=config["port"],
        camera_mode=config["camera_mode"],
        allowed_origins=config["allowed_origins"],
        environment=config["environment"],
        max_sessions=config["max_sessions"],
        max_vision_workers=config["max_vision_workers"],
        max_frame_bytes=config["max_frame_bytes"],
        max_frame_dimension=config["max_frame_dimension"]
    )

    loop = asyncio.get_running_loop()

    def _request_shutdown():
        asyncio.create_task(server.stop())

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _request_shutdown)
        except NotImplementedError:
            pass

    try:
        await server.start()
    finally:
        await server.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nServer interrupted.")
