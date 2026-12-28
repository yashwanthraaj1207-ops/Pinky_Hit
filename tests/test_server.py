import asyncio
import pytest

from unittest.mock import AsyncMock, MagicMock, patch

from backend.communication.server import GameServer


# ==================================================
# FIXTURE
# ==================================================

@pytest.fixture
def server():

    instance = GameServer(
        host="localhost",
        port=8765
    )

    yield instance

    instance.camera_executor.shutdown(
        wait=True,
        cancel_futures=True
    )


# ==================================================
# 1. SERVER INITIALIZATION
# ==================================================

def test_server_initialization(server):

    assert server.host == "localhost"
    assert server.port == 8765

    assert server.bridge is None
    assert server.is_running is False

    assert server.game_task is None
    assert server.websocket_manager is not None


# ==================================================
# 2. VALID CONFIGURATION
# ==================================================

def test_validate_config():

    config = GameServer.validate_config({

        "difficulty": "medium",
        "total_overs": 5,
        "max_wickets": 10,
        "toss_choice": "even",
        "decision": "bat"

    })

    assert config["difficulty"] == "medium"
    assert config["total_overs"] == 5
    assert config["max_wickets"] == 10


# ==================================================
# 3. INVALID DIFFICULTY
# ==================================================

def test_invalid_difficulty():

    with pytest.raises(ValueError):

        GameServer.validate_config({

            "difficulty": "expert"

        })


# ==================================================
# 4. INVALID OVERS
# ==================================================

@pytest.mark.parametrize(
    "overs",
    [0, -1, "five", True, 2.5]
)
def test_invalid_overs(overs):

    with pytest.raises(ValueError):

        GameServer.validate_config({

            "total_overs": overs

        })


# ==================================================
# 5. INVALID WICKETS
# ==================================================

@pytest.mark.parametrize(
    "wickets",
    [0, 11, -1, "ten", True]
)
def test_invalid_wickets(wickets):

    with pytest.raises(ValueError):

        GameServer.validate_config({

            "max_wickets": wickets

        })


# ==================================================
# 6. INVALID TOSS CHOICE
# ==================================================

def test_invalid_toss_choice():

    with pytest.raises(ValueError):

        GameServer.validate_config({

            "toss_choice": "random"

        })


# ==================================================
# 7. INVALID DECISION
# ==================================================

def test_invalid_decision():

    with pytest.raises(ValueError):

        GameServer.validate_config({

            "decision": "run"

        })


# ==================================================
# 8. START GAME
# ==================================================

def test_start_game(server):

    async def run():

        mock_bridge = MagicMock()

        mock_bridge.start_game.return_value = {

            "status": "TOSS_STARTED"

        }

        with patch(
            "backend.communication.server.VisionGameBridge",
            return_value=mock_bridge
        ):

            server.websocket_manager.broadcast = AsyncMock()
            server.shared_predictor = MagicMock()
            server.shared_predictor.is_loaded.return_value = True

            await server.start_game({

                "difficulty": "medium",
                "total_overs": 5,
                "max_wickets": 10,
                "toss_choice": "even",
                "decision": "bat"

            })

            assert server.bridge is mock_bridge

            assert server.camera_mode == "remote"

            server.websocket_manager.broadcast.assert_awaited()

            await server.stop_game()

    asyncio.run(run())


# ==================================================
# 9. PREVENT DUPLICATE GAME
# ==================================================

def test_prevent_duplicate_game(server):

    async def run():

        server.bridge = MagicMock()

        server.websocket_manager.broadcast = AsyncMock()

        await server.start_game({})

        server.websocket_manager.broadcast.assert_awaited_once()

        server.bridge.close.assert_not_called()

    asyncio.run(run())


# ==================================================
# 10. HANDLE UNKNOWN COMMAND
# ==================================================

def test_unknown_command(server):

    async def run():

        websocket = MagicMock()

        server.websocket_manager.send_to_client = AsyncMock()

        await server.handle_message(

            websocket,

            {
                "type": "unknown_command",
                "payload": {}
            }

        )

        server.websocket_manager.send_to_client.assert_awaited_once()

        response = (
            server.websocket_manager
            .send_to_client
            .await_args.args[1]
        )

        assert response["type"] == "error"

    asyncio.run(run())


# ==================================================
# 11. INVALID PAYLOAD
# ==================================================

def test_invalid_payload(server):

    async def run():

        websocket = MagicMock()

        server.websocket_manager.send_to_client = AsyncMock()

        await server.handle_message(

            websocket,

            {
                "type": "start_game",
                "payload": "invalid"
            }

        )

        server.websocket_manager.send_to_client.assert_awaited_once()

        response = (
            server.websocket_manager
            .send_to_client
            .await_args.args[1]
        )

        assert response["type"] == "error"

    asyncio.run(run())


# ==================================================
# 12. SEND STATUS WITHOUT GAME
# ==================================================

def test_send_status_without_game(server):

    async def run():

        websocket = MagicMock()

        server.websocket_manager.send_to_client = AsyncMock()

        await server.send_status(websocket)

        response = (
            server.websocket_manager
            .send_to_client
            .await_args.args[1]
        )

        assert response["type"] == "game_status"

        assert response["data"]["phase"] == "NOT_STARTED"

    asyncio.run(run())


# ==================================================
# 13. SEND SCOREBOARD WITHOUT GAME
# ==================================================

def test_send_scoreboard_without_game(server):

    async def run():

        websocket = MagicMock()

        server.websocket_manager.send_to_client = AsyncMock()

        await server.send_scoreboard(websocket)

        response = (
            server.websocket_manager
            .send_to_client
            .await_args.args[1]
        )

        assert response["type"] == "scoreboard"
        assert response["data"] == {}

    asyncio.run(run())


# ==================================================
# 14. STOP GAME WITHOUT BRIDGE
# ==================================================

def test_stop_game_without_bridge(server):

    async def run():

        server.websocket_manager.broadcast = AsyncMock()

        await server.stop_game()

        assert server.bridge is None

        server.websocket_manager.broadcast.assert_awaited_once()

    asyncio.run(run())


# ==================================================
# 15. STOP SERVER
# ==================================================

def test_stop_server(server):

    async def run():

        server.websocket_manager.stop_server = AsyncMock()

        server.websocket_manager.broadcast = AsyncMock()

        await server.stop()

        assert server.is_running is False

        server.websocket_manager.stop_server.assert_awaited_once()

        assert server.camera_executor._shutdown is True

    asyncio.run(run())