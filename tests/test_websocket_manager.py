import asyncio
import json

import pytest
from unittest.mock import AsyncMock, MagicMock

from backend.communication.websocket_manager import WebSocketManager


# ==================================================
# MOCK WEBSOCKET CLIENT
# ==================================================

class MockWebSocket:

    def __init__(self, messages=None):

        self.messages = messages or []
        self.sent_messages = []

    async def send(self, message):

        self.sent_messages.append(message)

    def __aiter__(self):

        self._iterator = iter(self.messages)
        return self

    async def __anext__(self):

        try:
            return next(self._iterator)

        except StopIteration:
            raise StopAsyncIteration


# ==================================================
# 1. INITIALIZATION
# ==================================================

def test_initialization():

    manager = WebSocketManager()

    assert manager.clients == set()
    assert manager.server is None
    assert manager.on_message is None


# ==================================================
# 2. REGISTER CLIENT
# ==================================================

def test_register_client():

    async def run():

        manager = WebSocketManager()
        client = MockWebSocket()

        await manager.register_client(client)

        assert client in manager.clients
        assert len(manager.clients) == 1

    asyncio.run(run())


# ==================================================
# 3. UNREGISTER CLIENT
# ==================================================

def test_unregister_client():

    async def run():

        manager = WebSocketManager()
        client = MockWebSocket()

        manager.clients.add(client)

        await manager.unregister_client(client)

        assert client not in manager.clients
        assert len(manager.clients) == 0

    asyncio.run(run())


# ==================================================
# 4. SEND MESSAGE
# ==================================================

def test_send_message():

    async def run():

        manager = WebSocketManager()
        client = MockWebSocket()

        message = {
            "type": "game_started",
            "data": {
                "status": "TOSS_STARTED"
            }
        }

        await manager.send_to_client(
            client,
            message
        )

        assert len(client.sent_messages) == 1

        received = json.loads(
            client.sent_messages[0]
        )

        assert received == message

    asyncio.run(run())


# ==================================================
# 5. BROADCAST MESSAGE
# ==================================================

def test_broadcast_message():

    async def run():

        manager = WebSocketManager()

        client1 = MockWebSocket()
        client2 = MockWebSocket()

        manager.clients.add(client1)
        manager.clients.add(client2)

        message = {
            "type": "BALL_COMPLETED",
            "data": {
                "runs_scored": 4
            }
        }

        await manager.broadcast(message)

        assert len(client1.sent_messages) == 1
        assert len(client2.sent_messages) == 1

        received1 = json.loads(
            client1.sent_messages[0]
        )

        received2 = json.loads(
            client2.sent_messages[0]
        )

        assert received1 == message
        assert received2 == message

    asyncio.run(run())


# ==================================================
# 6. BROADCAST WITH NO CLIENTS
# ==================================================

def test_broadcast_without_clients():

    async def run():

        manager = WebSocketManager()

        await manager.broadcast({
            "type": "test"
        })

        assert len(manager.clients) == 0

    asyncio.run(run())


# ==================================================
# 7. HANDLE VALID JSON MESSAGE
# ==================================================

def test_handle_valid_json():

    async def run():

        manager = WebSocketManager()

        client = MockWebSocket([
            json.dumps({
                "type": "start_game",
                "payload": {
                    "difficulty": "medium"
                }
            })
        ])

        callback = AsyncMock()

        manager.on_message = callback

        await manager.handle_client(client)

        callback.assert_awaited_once()

        args = callback.await_args.args

        assert args[0] is client

        assert args[1]["type"] == "start_game"

        assert args[1]["payload"]["difficulty"] == "medium"

        assert client not in manager.clients

    asyncio.run(run())


# ==================================================
# 8. HANDLE INVALID JSON
# ==================================================

def test_handle_invalid_json():

    async def run():

        manager = WebSocketManager()

        client = MockWebSocket([
            "{invalid json"
        ])

        await manager.handle_client(client)

        assert len(client.sent_messages) == 1

        response = json.loads(
            client.sent_messages[0]
        )

        assert response["type"] == "error"
        assert response["message"] == "Invalid JSON."

    asyncio.run(run())


# ==================================================
# 9. HANDLE NON-DICTIONARY JSON
# ==================================================

def test_handle_non_dictionary_json():

    async def run():

        manager = WebSocketManager()

        client = MockWebSocket([
            json.dumps([1, 2, 3])
        ])

        await manager.handle_client(client)

        assert len(client.sent_messages) == 1

        response = json.loads(
            client.sent_messages[0]
        )

        assert response["type"] == "error"

        assert (
            response["message"]
            == "Message must be a JSON object."
        )

    asyncio.run(run())


# ==================================================
# 10. HANDLE CLIENT WITHOUT CALLBACK
# ==================================================

def test_handle_client_without_callback():

    async def run():

        manager = WebSocketManager()

        client = MockWebSocket([
            json.dumps({
                "type": "get_status"
            })
        ])

        await manager.handle_client(client)

        assert len(client.sent_messages) == 0

        assert client not in manager.clients

    asyncio.run(run())


# ==================================================
# 11. START SERVER
# ==================================================

def test_start_server(monkeypatch):

    async def run():

        manager = WebSocketManager()

        fake_server = MagicMock()
        fake_server.wait_closed = AsyncMock()

        serve_mock = AsyncMock(
            return_value=fake_server
        )

        monkeypatch.setattr(
            "backend.communication.websocket_manager.websockets.serve",
            serve_mock
        )

        callback = AsyncMock()

        await manager.start_server(
            host="localhost",
            port=8765,
            on_message=callback
        )

        serve_mock.assert_awaited_once()

        assert manager.server is fake_server
        assert manager.on_message is callback

        fake_server.wait_closed.assert_awaited_once()

    asyncio.run(run())


# ==================================================
# 12. STOP SERVER
# ==================================================

def test_stop_server():

    async def run():

        manager = WebSocketManager()

        fake_server = MagicMock()

        fake_server.close = MagicMock()

        fake_server.wait_closed = AsyncMock()

        manager.server = fake_server

        await manager.stop_server()

        fake_server.close.assert_called_once()

        fake_server.wait_closed.assert_awaited_once()

        assert manager.server is None

    asyncio.run(run())


# ==================================================
# 13. STOP SERVER WHEN NOT RUNNING
# ==================================================

def test_stop_server_when_not_running():

    async def run():

        manager = WebSocketManager()

        await manager.stop_server()

        assert manager.server is None

    asyncio.run(run())