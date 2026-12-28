import pytest
from unittest.mock import patch

from backend.communication.vision_game_bridge import VisionGameBridge


# =============================================
# FIXTURE
# =============================================

@pytest.fixture
def bridge():

    with patch(
        "backend.communication.vision_game_bridge.VisionPipeline"
    ) as mock_vision:

        with patch(
            "backend.communication.vision_game_bridge.GameController"
        ) as mock_game:

            instance = VisionGameBridge()

            instance.vision = mock_vision.return_value
            instance.game = mock_game.return_value

            yield instance


# =============================================
# TEST 1: INITIALIZATION
# =============================================

def test_bridge_initialization(bridge):

    assert bridge.is_running is False
    assert bridge.phase == "NOT_STARTED"
    assert bridge.awaiting_release is False

    assert bridge.toss_choice is None
    assert bridge.human_decision is None

    assert bridge.toss_result is None
    assert bridge.match_result is None


# =============================================
# TEST 2: START GAME
# =============================================

def test_start_game(bridge):

    result = bridge.start_game(
        toss_choice="even",
        decision="bat"
    )

    assert bridge.phase == "TOSS"
    assert bridge.is_running is True

    assert bridge.toss_choice == "even"
    assert bridge.human_decision == "bat"

    assert result["status"] == "TOSS_STARTED"

    bridge.vision.start.assert_called_once()


# =============================================
# TEST 3: INVALID TOSS CHOICE
# =============================================

def test_invalid_toss_choice(bridge):

    with pytest.raises(ValueError):

        bridge.start_game(
            toss_choice="invalid",
            decision="bat"
        )

    bridge.vision.start.assert_not_called()


# =============================================
# TEST 4: INVALID DECISION
# =============================================

def test_invalid_decision(bridge):

    with pytest.raises(ValueError):

        bridge.start_game(
            toss_choice="even",
            decision="invalid"
        )

    bridge.vision.start.assert_not_called()


# =============================================
# TEST 5: TOSS COMPLETION
# =============================================

def test_toss_completion(bridge):

    bridge.start_game(
        toss_choice="even",
        decision="bat"
    )

    bridge.vision.process_frame.return_value = (
        "frame",
        5
    )

    bridge.vision.hand_present = True

    bridge.game.start_match_after_toss.return_value = {

        "toss": {
            "human_move": 5,
            "ai_move": 3,
            "total": 8,
            "result": "even",
            "human_choice": "even",
            "winner": "Human"
        },

        "match": {
            "toss_winner": "Human",
            "decision": "bat",
            "batting_first": "Human",
            "bowling_first": "AI"
        }

    }

    frame, result = bridge.process_game_frame()

    assert frame == "frame"

    assert result["type"] == "TOSS_COMPLETED"

    assert result["status"] == "MATCH_STARTED"

    assert bridge.phase == "MATCH"

    assert bridge.awaiting_release is True

    bridge.game.start_match_after_toss.assert_called_once_with(
        human_move=5,
        toss_choice="even",
        human_decision="bat"
    )


# =============================================
# TEST 6: TOSS GESTURE NOT COUNTED AS BALL
# =============================================

def test_toss_gesture_not_counted_as_ball(bridge):

    bridge.start_game()

    bridge.vision.process_frame.return_value = (
        "frame",
        5
    )

    bridge.vision.hand_present = True

    bridge.game.start_match_after_toss.return_value = {

        "toss": {
            "winner": "Human"
        },

        "match": {
            "batting_first": "Human"
        }

    }

    bridge.process_game_frame()

    # Same gesture remains present.

    frame, result = bridge.process_game_frame()

    assert frame == "frame"
    assert result is None

    bridge.game.play_ball.assert_not_called()


# =============================================
# TEST 7: HAND RELEASE UNLOCKS NEXT MOVE
# =============================================

def test_hand_release(bridge):

    bridge.start_game()

    bridge.awaiting_release = True

    bridge.vision.process_frame.return_value = (
        "frame",
        None
    )

    bridge.vision.hand_present = False

    frame, result = bridge.process_game_frame()

    assert frame == "frame"
    assert result is None

    assert bridge.awaiting_release is False


# =============================================
# TEST 8: MATCH COMPLETION
# =============================================

def test_match_completion(bridge):

    bridge.start_game()

    bridge.phase = "MATCH"

    bridge.vision.process_frame.return_value = (
        "frame",
        5
    )

    bridge.vision.hand_present = True

    bridge.game.play_ball.return_value = {

        "human_move": 5,
        "ai_move": 3,

        "result": {}

    }

    bridge.game.get_match_status.return_value = {
        "status": "COMPLETED"
    }

    frame, result = bridge.process_game_frame()

    assert frame == "frame"

    assert result["type"] == "MATCH_COMPLETED"

    assert bridge.phase == "COMPLETED"

    assert bridge.awaiting_release is True


# =============================================
# TEST 9: CLOSE BRIDGE
# =============================================

def test_close_bridge(bridge):

    bridge.start_game()

    bridge.close()

    assert bridge.is_running is False

    assert bridge.phase == "STOPPED"

    assert bridge.awaiting_release is False

    bridge.vision.close.assert_called_once()


# =============================================
# TEST 10: INVALID TOSS GESTURE
# =============================================

def test_invalid_toss_gesture(bridge):

    bridge.start_game()

    bridge.vision.process_frame.return_value = (
        "frame",
        11
    )

    bridge.vision.hand_present = True

    frame, result = bridge.process_game_frame()

    assert frame == "frame"

    assert result["type"] == "INVALID_TOSS_MOVE"

    assert bridge.phase == "TOSS"

    assert bridge.awaiting_release is True

    bridge.game.start_match_after_toss.assert_not_called()


# =============================================
# TEST 11: NO FRAME AVAILABLE
# =============================================

def test_no_frame_available(bridge):

    bridge.start_game()

    bridge.vision.process_frame.return_value = (
        None,
        None
    )

    frame, result = bridge.process_game_frame()

    assert frame is None
    assert result is None


# =============================================
# TEST 12: CAMERA START FAILURE
# =============================================

def test_camera_start_failure(bridge):

    bridge.vision.start.side_effect = RuntimeError(
        "Camera initialization failed"
    )

    with pytest.raises(RuntimeError):

        bridge.start_game(
            toss_choice="even",
            decision="bat"
        )

    assert bridge.is_running is False

    assert bridge.phase == "STOPPED"

    bridge.vision.close.assert_called_once()


# =============================================
# TEST 13: GAME STATUS
# =============================================

def test_get_game_status(bridge):

    bridge.game.get_match_status.return_value = {
        "status": "NOT_STARTED"
    }

    status = bridge.get_game_status()

    assert status["phase"] == "NOT_STARTED"

    assert status["match_status"]["status"] == "NOT_STARTED"


# =============================================
# TEST 14: SCOREBOARD BEFORE TOSS
# =============================================

def test_scoreboard_before_toss(bridge):

    scoreboard = bridge.get_scoreboard()

    assert scoreboard == {}

    bridge.game.get_scoreboard.assert_not_called()


# =============================================
# TEST 15: SCOREBOARD DURING MATCH
# =============================================

def test_scoreboard_during_match(bridge):

    bridge.phase = "MATCH"

    expected_scoreboard = {
        "runs": 25,
        "wickets": 1,
        "overs": "2.3"
    }

    bridge.game.get_scoreboard.return_value = (
        expected_scoreboard
    )

    scoreboard = bridge.get_scoreboard()

    assert scoreboard == expected_scoreboard

    bridge.game.get_scoreboard.assert_called_once()


# =============================================
# TEST 16: PROCESSING WHEN GAME IS STOPPED
# =============================================

def test_process_when_stopped(bridge):

    frame, result = bridge.process_game_frame()

    assert frame is None
    assert result is None

    bridge.vision.process_frame.assert_not_called()


# =============================================
# TEST 17: HAND RELEASE DURING MATCH
# =============================================

def test_hand_release_during_match(bridge):

    bridge.start_game()

    bridge.phase = "MATCH"

    bridge.awaiting_release = True

    bridge.vision.process_frame.return_value = (
        "frame",
        None
    )

    bridge.vision.hand_present = False

    frame, result = bridge.process_game_frame()

    assert frame == "frame"

    assert result is None

    assert bridge.awaiting_release is False

    bridge.game.play_ball.assert_not_called()


# =============================================
# TEST 18: DUPLICATE TOSS PREVENTED & STABILIZER RESET
# =============================================

def test_duplicate_toss_prevented_and_stabilizer_reset(bridge):

    bridge.start_game(toss_choice="even", decision="bat")
    bridge.vision.process_frame.return_value = ("frame", 5)
    bridge.vision.hand_present = True
    bridge.game.start_match_after_toss.return_value = {
        "toss": {"human_move": 5, "ai_move": 3, "total": 8, "result": "even", "winner": "Human"},
        "match": {"batting_first": "Human", "bowling_first": "AI"}
    }

    bridge.process_game_frame()
    bridge.vision.gesture_stabilizer.reset.assert_called_once()

    # Even if phase were forced back to TOSS, existing toss_result blocks duplicate execution.
    bridge.phase = "TOSS"
    bridge.awaiting_release = False
    frame, result = bridge.process_game_frame()
    assert frame == "frame"
    assert result is None
    assert bridge.phase == "MATCH"
    bridge.game.start_match_after_toss.assert_called_once()