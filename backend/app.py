"""Vercel ASGI entrypoint for the Pinky Hit backend.

Adapts Vercel/FastAPI WebSocket connections to the existing GameServer so the
game protocol, frame processing, KNN predictor, and session cleanup are reused.
"""
import json
import logging
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from communication.server import GameServer, load_server_config

logger = logging.getLogger("pinky-hit")

# Vercel sets VERCEL in its function environment. Enable production origin
# validation there unless ENVIRONMENT is explicitly configured.
if os.getenv("VERCEL") and not os.getenv("ENVIRONMENT"):
    os.environ["ENVIRONMENT"] = "production"

_config = load_server_config()
game_server = GameServer(
    host=_config["host"],
    port=_config["port"],
    camera_mode="remote",  # The browser supplies camera frames over WebSocket.
    allowed_origins=_config["allowed_origins"],
    environment=_config["environment"],
    max_sessions=_config["max_sessions"],
    max_vision_workers=_config["max_vision_workers"],
    max_frame_bytes=_config["max_frame_bytes"],
    max_frame_dimension=_config["max_frame_dimension"],
)

app = FastAPI(
    title="Pinky Hit Hand Cricket AI",
    version="2.0.0",
    description="WebSocket API for the Pinky Hit hand-cricket game.",
)


class FastAPIWebSocketAdapter:
    """Expose the send() method expected by the existing WebSocket manager."""

    def __init__(self, websocket: WebSocket):
        self.websocket = websocket

    async def send(self, message: str):
        await self.websocket.send_text(message)


@app.get("/")
@app.get("/health")
@app.get("/healthz")
async def health():
    """Lightweight health endpoint; does not load the ML model."""
    return game_server.get_health_payload()


@app.websocket("/")
@app.websocket("/ws")
async def game_websocket(websocket: WebSocket):
    """Serve the existing Pinky Hit JSON message protocol over ASGI WebSockets."""
    origin = websocket.headers.get("origin")
    if origin and not game_server.is_origin_allowed(origin):
        await websocket.close(code=1008, reason="Origin not allowed")
        return

    await websocket.accept()
    client = FastAPIWebSocketAdapter(websocket)

    try:
        while True:
            raw_message = await websocket.receive_text()

            try:
                message = json.loads(raw_message)
            except json.JSONDecodeError:
                await client.send(json.dumps({
                    "type": "error",
                    "message": "Invalid JSON."
                }))
                continue

            if not isinstance(message, dict):
                await client.send(json.dumps({
                    "type": "error",
                    "message": "Message must be a JSON object."
                }))
                continue

            await game_server.handle_message(client, message)

    except WebSocketDisconnect:
        logger.info("Pinky Hit WebSocket client disconnected.")
    except Exception:
        logger.exception("Unexpected Pinky Hit WebSocket error.")
        try:
            await websocket.close(code=1011, reason="Internal server error")
        except Exception:
            pass
    finally:
        # Reuse existing cleanup to release the game bridge and session resources.
        await game_server.handle_disconnect(client)
