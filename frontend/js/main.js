// ============================================
// PINKY HIT - MAIN CONTROLLER
// Python Backend Integrated Version
// Phases: IDLE | TOSS_PENDING | TOSS_ANIMATION | TOSS_RESULT
//         MATCH_INTRO | MATCH_RUNNING | MATCH_COMPLETED | RESULT_SCREEN
// ============================================

(() => {

    // ========================================
    // DOM ELEMENTS
    // ========================================

    const screens = [...document.querySelectorAll(".screen")];
    const toast = document.getElementById("toast");

    const startButton = document.getElementById("startMatchBtn");
    const quitButton = document.getElementById("quitMatchBtn");
    const playAgainButton = document.getElementById("playAgainBtn");
    const resultHomeButton = document.getElementById("resultHomeBtn");
    const clearHistoryButton = document.getElementById("clearHistoryBtn");

    let gamePhase = "IDLE";
    let matchStarting = false;
    let activeMatchSession = false;
    let tossCompletedHandled = false;
    let tossStartSoundPlayed = false;
    let matchIntroHandled = false;
    let matchCompletedHandled = false;
    let lastInningsNumber = 1;
    let lastGestureKey = null;
    let prevBackendConnected = Boolean(window.GameSocket && window.GameSocket.connected);
    let lastHoveredBtn = null;
    let activeMatchId = null;
    let activeConfig = null;
    let toastTimer = null;
    let completionNavTimer = null;
    let inningsAudioTimers = [];
    let pendingBalls = [];

    const audioSfx = (name, options) => {
        if (window.PinkyAudio && typeof window.PinkyAudio.playSound === "function") {
            window.PinkyAudio.playSound(name, options);
        }
    };
    const HOME_MUSIC_RATE = 1.25;
    const audioMusic = (name, loop = true, fadeMs = 550, rate = 1) => {
        if (window.PinkyAudio && typeof window.PinkyAudio.playMusic === "function") {
            window.PinkyAudio.playMusic(name, loop, fadeMs, rate);
        }
    };
    const audioStopMusic = (fadeMs = 350) => {
        if (window.PinkyAudio && typeof window.PinkyAudio.stopMusic === "function") {
            window.PinkyAudio.stopMusic(fadeMs);
        }
    };
    const audioStopAmbient = (fadeMs = 350) => {
        if (window.PinkyAudio && typeof window.PinkyAudio.stopAmbient === "function") {
            window.PinkyAudio.stopAmbient(fadeMs);
        }
    };
    const clearInningsAudioTimers = () => {
        inningsAudioTimers.forEach(clearTimeout);
        inningsAudioTimers = [];
    };

    window.PinkyGameState = {
        getPhase: () => gamePhase
    };


    // ========================================
    // HELPERS
    // ========================================

    function createMatchId() {
        return `match_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    }

    function cancelCompletionNavigation() {
        if (completionNavTimer !== null) {
            clearTimeout(completionNavTimer);
            completionNavTimer = null;
        }
    }

    function hideAnnouncements() {
        if (
            window.PinkyAnnouncements &&
            typeof window.PinkyAnnouncements.hide === "function"
        ) {
            window.PinkyAnnouncements.hide();
        }
    }

    function resetSessionGuards() {
        tossCompletedHandled = false;
        tossStartSoundPlayed = false;
        matchIntroHandled = false;
        matchCompletedHandled = false;
        lastInningsNumber = 1;
        lastGestureKey = null;
        clearInningsAudioTimers();
        pendingBalls = [];
    }

    function releaseCameraAndSession(sendStopCommand = false) {
        cancelCompletionNavigation();
        hideAnnouncements();

        if (
            sendStopCommand &&
            window.GameSocket &&
            window.GameSocket.connected
        ) {
            window.GameSocket.emit("stop_game");
        }

        if (
            window.PinkyCamera &&
            typeof window.PinkyCamera.stop === "function"
        ) {
            window.PinkyCamera.stop("CAMERA STOPPED");
        }

        gamePhase = "IDLE";
        matchStarting = false;
        activeMatchSession = false;
        activeConfig = null;
        pendingBalls = [];

        if (startButton) {
            startButton.disabled = false;
        }
    }

    function checkInningsTransition(status) {
        if (!status || !status.match_status) return;
        if (gamePhase === "MATCH_COMPLETED" || gamePhase === "RESULT_SCREEN") return;
        const inningsNum = Number(status.match_status.current_innings);
        if (inningsNum === 2 && lastInningsNumber === 1) {
            lastInningsNumber = 2;
            clearInningsAudioTimers();
            audioSfx("innings_complete");
            inningsAudioTimers.push(setTimeout(() => {
                if (activeMatchSession && gamePhase !== "MATCH_COMPLETED" && gamePhase !== "RESULT_SCREEN") {
                    audioSfx("innings_start");
                }
            }, 900));
            inningsAudioTimers.push(setTimeout(() => {
                if (activeMatchSession && gamePhase !== "MATCH_COMPLETED" && gamePhase !== "RESULT_SCREEN") {
                    audioSfx("target_chase");
                }
            }, 1650));
        }
    }

    function processBallMessage(message) {
        const data = message.data || {};
        const nested = data.result && typeof data.result === "object" ? data.result : {};
        const humanMove = data.human_move ?? nested.human_move;

        if (humanMove !== undefined && humanMove !== null) {
            if (humanMove !== lastGestureKey) {
                lastGestureKey = humanMove;
                audioSfx("gesture_detected");
            }
            if (gamePhase !== "MATCH_COMPLETED" && gamePhase !== "RESULT_SCREEN") {
                audioSfx("gesture_confirmed");
            }
        }

        if (
            window.HandCricketGame &&
            typeof window.HandCricketGame.applyBackendBall === "function"
        ) {
            window.HandCricketGame.applyBackendBall({
                ...data,
                scoreboard: message.scoreboard,
                status: message.status
            });
        }

        if (
            window.HandCricketGame &&
            typeof window.HandCricketGame.applyBackendStatus === "function"
        ) {
            window.HandCricketGame.applyBackendStatus(message.status);
        }

        checkInningsTransition(message.status);
    }

    function flushPendingBalls() {
        const queued = pendingBalls;
        pendingBalls = [];
        queued.forEach(msg => {
            if (gamePhase === "MATCH_RUNNING") {
                processBallMessage(msg);
            }
        });
    }

    function runMatchIntro(match, status) {
        if (matchIntroHandled) return;
        matchIntroHandled = true;
        gamePhase = "MATCH_INTRO";

        const matchStatus = (status && status.match_status) || {};
        const battingTeam =
            match.batting_first ||
            matchStatus.batting_team ||
            "Human";
        const bowlingTeam =
            match.bowling_first ||
            matchStatus.bowling_team ||
            (String(battingTeam).toLowerCase() === "human" ? "AI" : "Human");

        const finishIntro = () => {
            if (gamePhase === "IDLE" || gamePhase === "MATCH_COMPLETED" || gamePhase === "RESULT_SCREEN") {
                return;
            }
            gamePhase = "MATCH_RUNNING";
            audioSfx("innings_start");
            audioMusic("match_theme", true, 550);
            flushPendingBalls();
        };

        if (
            window.PinkyAnnouncements &&
            typeof window.PinkyAnnouncements.playMatchIntro === "function"
        ) {
            window.PinkyAnnouncements.playMatchIntro({
                battingTeam,
                bowlingTeam,
                totalOvers: activeConfig?.total_overs ?? 5,
                maxWickets: activeConfig?.max_wickets ?? 10,
                difficulty: activeConfig?.difficulty ?? "medium",
                onComplete: finishIntro
            });
        } else {
            finishIntro();
        }
    }


    // ========================================
    // SCREEN NAVIGATION (WITH CRYSTAL TRANSITIONS)
    // ========================================

    function applyScreenSwitch(id) {
        if (
            id === "scoreboardScreen" &&
            window.ScoreboardUI &&
            typeof window.ScoreboardUI.renderHistory === "function"
        ) {
            window.ScoreboardUI.renderHistory();
        }

        screens.forEach(screen => {
            const isTarget = screen.id === id;
            screen.classList.toggle("active", isTarget);
            screen.setAttribute("aria-hidden", isTarget ? "false" : "true");
        });

        // Home snowfall runs exclusively when #homeScreen is active.
        if (window.PinkySnowfall) {
            if (id === "homeScreen" && typeof window.PinkySnowfall.start === "function") {
                window.PinkySnowfall.start();
            } else if (typeof window.PinkySnowfall.pause === "function") {
                window.PinkySnowfall.pause();
            }
        }

        // Screen-scoped background music & ambience (no overlap between home & match music)
        const isMenuScreen = (
            id === "homeScreen" ||
            id === "teamScreen" ||
            id === "scoreboardScreen" ||
            id === "settingsScreen" ||
            id === "setupScreen" ||
            id === "calibrationScreen"
        );
        if (window.PinkyCalibration && typeof window.PinkyCalibration.onScreenChange === "function") {
            window.PinkyCalibration.onScreenChange(id);
        }
        if (isMenuScreen && !activeMatchSession) {
            audioMusic("home_theme", true, 550, HOME_MUSIC_RATE);
            audioStopAmbient(200);
        } else if (id === "resultScreen") {
            audioStopMusic(300);
            audioStopAmbient(300);
            audioSfx("result_screen");
        }
    }

    function navigate(id, options = {}) {
        if (!id) return;

        const currentScreen = screens.find(screen => screen.classList.contains("active"));
        const isSameScreen = Boolean(currentScreen && currentScreen.id === id);

        if (id !== "matchScreen" && id !== "resultScreen") {
            cancelCompletionNavigation();
        }

        if (options.instant) {
            applyScreenSwitch(id);
            return;
        }

        if (isSameScreen) {
            return;
        }

        if (
            window.PinkyTransitions &&
            typeof window.PinkyTransitions.play === "function"
        ) {
            window.PinkyTransitions.play(() => applyScreenSwitch(id));
            return;
        }

        applyScreenSwitch(id);
    }


    // ========================================
    // NOTIFICATIONS
    // ========================================

    function notify(message) {
        if (!toast) return;

        toast.textContent = String(message || "");
        toast.classList.remove("show");

        if (toastTimer) {
            clearTimeout(toastTimer);
        }

        void toast.offsetWidth;
        toast.classList.add("show");

        toastTimer = setTimeout(() => {
            toast.classList.remove("show");
            toastTimer = null;
        }, 3000);
    }


    // ========================================
    // NAVIGATION BUTTONS
    // ========================================

    function triggerArcadePress(button) {
        if (!button || !button.classList.contains("pixel-nav-btn")) return;
        button.classList.remove("is-releasing", "is-pressed");
        void button.offsetWidth;
        button.classList.add("is-pressed");
        setTimeout(() => {
            button.classList.remove("is-pressed");
            button.classList.add("is-releasing");
            setTimeout(() => button.classList.remove("is-releasing"), 240);
        }, 120);
    }

    function getNavButtonSound(button) {
        const dest = button.dataset ? button.dataset.go : "";
        if (dest === "teamScreen") return "team_button";
        if (dest === "scoreboardScreen") return "scoreboard_button";
        if (dest === "setupScreen") return "play_button";
        if (dest === "settingsScreen") return "settings_button";
        if (dest === "homeScreen") return "button_back";
        return "button_click";
    }

    document.querySelectorAll("[data-go]").forEach(button => {
        button.addEventListener("click", () => {
            if (button.id === "resultHomeBtn") {
                return;
            }
            if (button.disabled) {
                audioSfx("button_disabled");
                return;
            }
            audioSfx(getNavButtonSound(button));
            triggerArcadePress(button);
            navigate(button.dataset.go);
        });
    });

    // Play the uploaded "Pinky Hit!" voice clip ONLY when clicking the home title artwork.
    const homeTitleHitbox = document.getElementById("homeTitleHitbox");
    if (homeTitleHitbox) {
        homeTitleHitbox.addEventListener("click", () => {
            audioSfx("pinky_hit_voice", { singleInstance: true, volume: 1.0, rate: 1.08 });
            homeTitleHitbox.classList.remove("is-ringing");
            void homeTitleHitbox.offsetWidth;
            homeTitleHitbox.classList.add("is-ringing");
            setTimeout(() => homeTitleHitbox.classList.remove("is-ringing"), 260);
        });
    }

    // Single delegated hover sound across arcade & menu buttons (avoids duplicate listeners).
    document.addEventListener("mouseover", event => {
        const target = event.target;
        const btn = target && typeof target.closest === "function"
            ? target.closest(".pixel-nav-btn, .pixel-btn, .icon-btn, .top-mute-btn")
            : null;
        if (!btn) {
            lastHoveredBtn = null;
            return;
        }
        if (btn === lastHoveredBtn || btn.disabled) return;
        lastHoveredBtn = btn;
        audioSfx("button_hover");
    });

    const homePlayBtn = document.getElementById("homePlayBtn");
    if (homePlayBtn) {
        homePlayBtn.addEventListener("click", () => {
            if (homePlayBtn.disabled) {
                audioSfx("button_disabled");
                return;
            }
            audioSfx("play_button");
            triggerArcadePress(homePlayBtn);
            if (
                window.PinkyCalibration &&
                typeof window.PinkyCalibration.handlePlayClick === "function"
            ) {
                window.PinkyCalibration.handlePlayClick();
            } else {
                navigate("setupScreen");
            }
        });
    }

    document.addEventListener("pinky-notify", event => {
        if (event.detail && event.detail.message) {
            notify(event.detail.message);
        }
    });

    document.addEventListener("navigate", event => {
        navigate(event.detail, event.options || {});
    });


    // ========================================
    // BACKEND CONNECTION
    // ========================================

    function wakeBackendHealth() {
        if (!window.PinkyConfig || typeof window.PinkyConfig.getHealthUrl !== "function") {
            return;
        }
        const healthUrl = window.PinkyConfig.getHealthUrl();
        if (!healthUrl || typeof fetch !== "function") return;
        fetch(healthUrl, { method: "GET", mode: "cors", cache: "no-store" }).catch(() => {
            // Silent wake-up ping for sleeping Render instances.
        });
    }

    async function connectBackend() {
        if (
            window.GameSocket &&
            typeof window.GameSocket.isConfigured === "function" &&
            !window.GameSocket.isConfigured()
        ) {
            notify("Backend URL not configured. Set BACKEND_WS_URL in Vercel.");
            return;
        }
        wakeBackendHealth();
        try {
            await window.GameSocket.connect();
            notify("Connected to Pinky Hit AI backend!");
        } catch (error) {
            console.error("Backend connection failed:", error);
            notify("Backend not connected. Retrying automatically...");
        }
    }

    connectBackend();


    // ========================================
    // MATCH CONFIGURATION
    // ========================================

    function getMatchConfig() {
        const playerCtx = (
            window.PinkyCalibration &&
            typeof window.PinkyCalibration.getActivePlayerContext === "function"
        )
            ? window.PinkyCalibration.getActivePlayerContext()
            : { player_id: null, use_default_model: false };

        const config = {
            difficulty: document.getElementById("difficulty").value,
            total_overs: Number(document.getElementById("totalOvers").value),
            max_wickets: Number(document.getElementById("maxWickets").value),
            toss_choice: document.getElementById("tossChoice").value,
            decision: document.getElementById("decision").value,
            use_default_model: Boolean(playerCtx.use_default_model)
        };
        if (playerCtx.player_id) {
            config.player_id = playerCtx.player_id;
        }
        return config;
    }


    // ========================================
    // START MATCH
    // ========================================

    if (startButton) {
        startButton.addEventListener("click", async () => {
            if (matchStarting) {
                audioSfx("button_disabled");
                return;
            }

            if (
                window.GameSocket &&
                typeof window.GameSocket.isConfigured === "function" &&
                !window.GameSocket.isConfigured()
            ) {
                audioSfx("button_disabled");
                notify("Backend URL not configured. Set BACKEND_WS_URL in Vercel.");
                return;
            }

            if (!window.GameSocket.connected) {
                notify("Connecting to backend...");
                try {
                    await window.GameSocket.connect();
                } catch {
                    audioSfx("button_disabled");
                    notify("Python backend is not connected!");
                    return;
                }
            }

            audioSfx("play_button");
            cancelCompletionNavigation();
            hideAnnouncements();
            resetSessionGuards();

            activeConfig = getMatchConfig();
            activeMatchId = createMatchId();
            gamePhase = "TOSS_PENDING";
            matchStarting = true;
            startButton.disabled = true;

            if (
                window.PinkyCamera &&
                typeof window.PinkyCamera.resetForMatch === "function"
            ) {
                window.PinkyCamera.resetForMatch();
            }

            // Navigate first so the visitor sees the camera status/prompt immediately.
            navigate("matchScreen");

            // Request browser webcam permission on user gesture (required by browsers).
            if (
                window.PinkyCamera &&
                typeof window.PinkyCamera.startCamera === "function"
            ) {
                try {
                    await window.PinkyCamera.startCamera();
                } catch (cameraError) {
                    releaseCameraAndSession(false);
                    notify(cameraError && cameraError.message ? cameraError.message : "Camera permission denied.");
                    return;
                }
            }

            const sent = window.GameSocket.emit("start_game", activeConfig);

            if (sent) {
                activeMatchSession = true;
                notify("Starting Pinky Hit...");
            } else {
                releaseCameraAndSession(false);
                notify("Unable to start match.");
            }
        });
    }


    // ========================================
    // GAME STARTED
    // ========================================

    window.GameSocket.on("game_started", message => {
        matchStarting = false;
        activeMatchSession = true;
        gamePhase = "TOSS_PENDING";
        resetSessionGuards();

        if (!activeMatchId) {
            activeMatchId = createMatchId();
        }

        if (startButton) {
            startButton.disabled = false;
        }

        const serverCameraMode =
            message && message.data && message.data.camera_mode
                ? message.data.camera_mode
                : "remote";

        if (serverCameraMode === "local") {
            if (
                window.PinkyCamera &&
                typeof window.PinkyCamera.useLocalStreamMode === "function"
            ) {
                window.PinkyCamera.useLocalStreamMode();
            }
        } else if (
            window.PinkyCamera &&
            typeof window.PinkyCamera.setActive === "function"
        ) {
            window.PinkyCamera.setActive(true, "LIVE CAMERA");
        }

        if (window.ScoreboardUI) {
            window.ScoreboardUI.reset();
        }

        if (
            window.HandCricketGame &&
            typeof window.HandCricketGame.initializeBackendMatch === "function"
        ) {
            window.HandCricketGame.initializeBackendMatch(
                activeConfig || message.data || {}
            );
        }

        navigate("matchScreen", { instant: true });
        audioStopMusic(260);
        audioStopAmbient(260);
        if (!tossStartSoundPlayed) {
            tossStartSoundPlayed = true;
            audioSfx("toss_start");
        }
        const modelInfo = message && message.data && message.data.model_info
            ? message.data.model_info
            : null;
        if (modelInfo && modelInfo.type === "personalized") {
            notify(`Game started (${modelInfo.selected_model_name || "Personalised KNN"})! Show 1–10 for the toss.`);
        } else {
            notify("Game started (Default KNN)! Show 1–10 to the camera for the toss.");
        }
    });


    // ========================================
    // TOSS COMPLETED (ANIMATION + ONCE-ONLY)
    // ========================================

    window.GameSocket.on("TOSS_COMPLETED", message => {
        if (tossCompletedHandled) {
            return;
        }
        tossCompletedHandled = true;
        audioSfx("gesture_confirmed");

        const data = message.data || message;
        const toss = data.toss || data;
        const match = data.match || {};

        if (
            window.HandCricketGame &&
            typeof window.HandCricketGame.applyBackendToss === "function"
        ) {
            window.HandCricketGame.applyBackendToss(message);
        }

        if (
            window.HandCricketGame &&
            typeof window.HandCricketGame.applyBackendStatus === "function"
        ) {
            window.HandCricketGame.applyBackendStatus(message.status);
        }

        if (toss && toss.winner) {
            const totalText = toss.total !== undefined && toss.result
                ? ` (${toss.human_move} + ${toss.ai_move} = ${toss.total} ${String(toss.result).toUpperCase()})`
                : "";
            notify(`Toss winner: ${toss.winner}${totalText}`);
        }

        // Play Coin Flip -> Winner Announcement -> Match Start Countdown
        if (
            window.PinkyAnnouncements &&
            typeof window.PinkyAnnouncements.playTossSequence === "function"
        ) {
            gamePhase = "TOSS_ANIMATION";
            window.PinkyAnnouncements.playTossSequence({
                toss,
                match,
                onPhase: phase => {
                    if (gamePhase !== "IDLE" && gamePhase !== "MATCH_COMPLETED") {
                        gamePhase = phase;
                    }
                },
                onComplete: () => {
                    if (gamePhase === "IDLE" || gamePhase === "MATCH_COMPLETED") {
                        return;
                    }
                    runMatchIntro(match, message.status);
                }
            });
        } else {
            gamePhase = "MATCH_RUNNING";
        }
    });


    // ========================================
    // INVALID TOSS MOVE
    // ========================================

    window.GameSocket.on("INVALID_TOSS_MOVE", message => {
        const data = message.data || message;
        audioSfx("gesture_invalid");
        notify(
            data.message ||
            message.message ||
            "Show a gesture between 1 and 10 for the toss."
        );
    });


    // ========================================
    // BALL COMPLETED (QUEUED IF ANNOUNCEMENT ACTIVE)
    // ========================================

    window.GameSocket.on("BALL_COMPLETED", message => {
        if (
            gamePhase === "TOSS_ANIMATION" ||
            gamePhase === "TOSS_RESULT" ||
            gamePhase === "MATCH_INTRO"
        ) {
            pendingBalls.push(message);
            return;
        }
        processBallMessage(message);
    });


    // ========================================
    // MATCH COMPLETED (WINNER ANNOUNCEMENT + ONCE-ONLY)
    // ========================================

    window.GameSocket.on("MATCH_COMPLETED", message => {
        if (matchCompletedHandled) {
            return;
        }
        matchCompletedHandled = true;
        gamePhase = "MATCH_COMPLETED";
        activeMatchSession = false;
        clearInningsAudioTimers();
        pendingBalls = [];
        audioStopMusic(300);
        audioStopAmbient(250);

        // Stop frontend live camera display immediately (backend releases webcam in game_loop finally).
        if (
            window.PinkyCamera &&
            typeof window.PinkyCamera.stop === "function"
        ) {
            window.PinkyCamera.stop("CAMERA STOPPED");
        }

        processBallMessage(message);

        let summaryInfo = null;
        if (
            window.HandCricketGame &&
            typeof window.HandCricketGame.finishBackendMatch === "function"
        ) {
            summaryInfo = window.HandCricketGame.finishBackendMatch(message, activeMatchId);
        }

        notify("Match completed!");
        cancelCompletionNavigation();

        const openResultScreen = () => {
            if (gamePhase !== "MATCH_COMPLETED") return;
            gamePhase = "RESULT_SCREEN";
            navigate("resultScreen");
        };

        if (
            window.PinkyAnnouncements &&
            typeof window.PinkyAnnouncements.playWinnerAnnouncement === "function"
        ) {
            window.PinkyAnnouncements.playWinnerAnnouncement({
                winner: summaryInfo?.winner || "TIE",
                firstInnings: summaryInfo?.firstInnings || null,
                secondInnings: summaryInfo?.secondInnings || null,
                maxWickets: summaryInfo?.maxWickets || 10,
                fallbackRuns: summaryInfo?.finalRuns || 0,
                fallbackWickets: summaryInfo?.finalWickets || 0,
                fallbackOvers: summaryInfo?.finalOvers || "0.0",
                onComplete: openResultScreen
            });
        } else {
            completionNavTimer = setTimeout(() => {
                completionNavTimer = null;
                openResultScreen();
            }, 1200);
        }
    });


    // ========================================
    // GAME STATUS
    // ========================================

    window.GameSocket.on("game_status", message => {
        const statusData = message.data || message;
        if (
            window.HandCricketGame &&
            typeof window.HandCricketGame.applyBackendStatus === "function"
        ) {
            window.HandCricketGame.applyBackendStatus(statusData);
        }
        checkInningsTransition(statusData);
    });


    // ========================================
    // SCOREBOARD
    // ========================================

    window.GameSocket.on("scoreboard", message => {
        if (
            window.ScoreboardUI &&
            typeof window.ScoreboardUI.update === "function"
        ) {
            window.ScoreboardUI.update(message.data || message);
        }
    });


    // ========================================
    // GAME STOPPED
    // ========================================

    window.GameSocket.on("game_stopped", () => {
        releaseCameraAndSession(false);
        resetSessionGuards();

        if (window.HandCricketGame) {
            window.HandCricketGame.reset();
        }
        if (window.ScoreboardUI) {
            window.ScoreboardUI.reset();
        }
    });


    // ========================================
    // GAME ERRORS
    // ========================================

    window.GameSocket.on("error", message => {
        console.error("Backend error:", message);

        matchStarting = false;
        if (startButton) {
            startButton.disabled = false;
        }

        const errorMessage =
            message.message ||
            message.data?.message ||
            message.error ||
            "Something went wrong!";

        if (/camera|webcam/i.test(String(errorMessage))) {
            audioSfx("camera_error");
        }

        notify(errorMessage);
    });


    // ========================================
    // BACKEND CONNECTION STATUS
    // ========================================

    document.addEventListener("backend-status", event => {
        const configured = event.detail.configured !== false;
        const connected = Boolean(event.detail.connected);

        if (connected !== prevBackendConnected) {
            prevBackendConnected = connected;
            audioSfx(connected ? "backend_connected" : "backend_disconnected");
        }

        if (!connected && window.PinkyCamera && typeof window.PinkyCamera.stop === "function") {
            window.PinkyCamera.stop(configured ? "BACKEND DISCONNECTED" : "BACKEND NOT CONFIGURED");
        }

        const gestureMessage = document.getElementById("gestureMessage");
        if (gestureMessage) {
            gestureMessage.textContent = connected
                ? "Ready — start match to enable camera"
                : configured
                    ? "Waiting for backend connection"
                    : "Set BACKEND_WS_URL in Vercel";
        }

        const label = document.getElementById("connectionState");
        if (label) {
            label.innerHTML = connected
                ? "<i></i> BACKEND CONNECTED"
                : configured
                    ? "<i></i> BACKEND DISCONNECTED"
                    : "<i></i> BACKEND NOT CONFIGURED";
            label.classList.toggle("is-connected", connected);
            label.classList.toggle("is-disconnected", !connected);
        }

        const settingsStatus = document.getElementById("settingsBackendStatus");
        const settingsText = document.getElementById("settingsBackendText");
        if (settingsStatus && settingsText) {
            settingsStatus.classList.toggle("is-connected", connected);
            settingsStatus.classList.toggle("is-disconnected", !connected);
            settingsText.textContent = connected
                ? "Python backend connected"
                : configured
                    ? "Python backend disconnected"
                    : "Backend URL not configured (set BACKEND_WS_URL)";
        }
    });

    document.dispatchEvent(new CustomEvent("backend-status", {
        detail: {
            connected: Boolean(window.GameSocket.connected),
            configured: Boolean(
                window.GameSocket &&
                typeof window.GameSocket.isConfigured === "function"
                    ? window.GameSocket.isConfigured()
                    : true
            )
        }
    }));


    // ========================================
    // QUIT MATCH (HOME)
    // ========================================

    if (quitButton) {
        quitButton.addEventListener("click", () => {
            if (window.PinkyTransitions && window.PinkyTransitions.isRunning()) {
                return;
            }
            audioSfx("button_back");
            releaseCameraAndSession(true);
            activeMatchId = null;
            resetSessionGuards();

            if (window.HandCricketGame) {
                window.HandCricketGame.reset();
            }
            if (window.ScoreboardUI) {
                window.ScoreboardUI.reset();
            }

            navigate("homeScreen");
            notify("Returning to home screen...");
        });
    }


    // ========================================
    // RESULT SCREEN HOME BUTTON
    // ========================================

    if (resultHomeButton) {
        resultHomeButton.addEventListener("click", () => {
            if (window.PinkyTransitions && window.PinkyTransitions.isRunning()) {
                return;
            }
            audioSfx("button_back");
            releaseCameraAndSession(true);
            activeMatchId = null;
            resetSessionGuards();

            if (window.HandCricketGame) {
                window.HandCricketGame.reset();
            }
            if (window.ScoreboardUI) {
                window.ScoreboardUI.reset();
            }

            navigate("homeScreen");
            notify("Match saved to scoreboard.");
        });
    }


    // ========================================
    // PLAY AGAIN
    // ========================================

    if (playAgainButton) {
        playAgainButton.addEventListener("click", () => {
            if (window.PinkyTransitions && window.PinkyTransitions.isRunning()) {
                return;
            }
            audioSfx("play_button");
            releaseCameraAndSession(true);
            activeMatchId = null;
            resetSessionGuards();

            if (window.HandCricketGame) {
                window.HandCricketGame.reset();
            }
            if (window.ScoreboardUI) {
                window.ScoreboardUI.reset();
            }

            navigate("setupScreen");
            notify("Configure your next match!");
        });
    }


    // ========================================
    // CLEAR SAVED SCOREBOARD HISTORY
    // ========================================

    if (clearHistoryButton) {
        clearHistoryButton.addEventListener("click", () => {
            if (
                window.ScoreboardUI &&
                typeof window.ScoreboardUI.loadHistory === "function" &&
                window.ScoreboardUI.loadHistory().length === 0
            ) {
                audioSfx("button_disabled");
                notify("Match history is already empty.");
                return;
            }

            audioSfx("button_click");
            if (window.confirm("Clear all saved match history?")) {
                if (
                    window.ScoreboardUI &&
                    typeof window.ScoreboardUI.clearHistory === "function"
                ) {
                    window.ScoreboardUI.clearHistory();
                }
                notify("Match history cleared.");
            }
        });
    }


    // ========================================
    // AUDIO SETTINGS (PERSISTED VIA localStorage)
    // ========================================

    const masterSlider = document.getElementById("audioMasterVolume");
    const masterValue = document.getElementById("audioMasterValue");
    const musicSlider = document.getElementById("audioMusicVolume");
    const musicValue = document.getElementById("audioMusicValue");
    const sfxSlider = document.getElementById("audioSfxVolume");
    const sfxValue = document.getElementById("audioSfxValue");
    const muteButton = document.getElementById("audioMuteBtn");
    const topMuteButton = document.getElementById("topMuteBtn");
    const topMuteIcon = document.getElementById("topMuteIcon");
    const musicToggle = document.getElementById("audioMusicToggle");
    const sfxToggle = document.getElementById("audioSfxToggle");

    const SOUND_ON_ICON = "assets/icons/sound_on.png";
    const SOUND_OFF_ICON = "assets/icons/sound_off.png";
    if (typeof Image === "function") {
        const preloadOn = new Image();
        preloadOn.src = SOUND_ON_ICON;
        const preloadOff = new Image();
        preloadOff.src = SOUND_OFF_ICON;
    }

    function syncAudioSettingsUI() {
        if (!window.PinkyAudio || typeof window.PinkyAudio.getSettings !== "function") {
            return;
        }
        const cfg = window.PinkyAudio.getSettings();
        const isMuted = Boolean(cfg.muted);
        const mPct = Math.round(cfg.masterVolume * 100);
        const muPct = Math.round(cfg.musicVolume * 100);
        const sPct = Math.round(cfg.sfxVolume * 100);

        if (masterSlider) masterSlider.value = String(mPct);
        if (masterValue) masterValue.textContent = `${mPct}%`;
        if (musicSlider) musicSlider.value = String(muPct);
        if (musicValue) musicValue.textContent = `${muPct}%`;
        if (sfxSlider) sfxSlider.value = String(sPct);
        if (sfxValue) sfxValue.textContent = `${sPct}%`;
        if (musicToggle) musicToggle.checked = Boolean(cfg.musicEnabled);
        if (sfxToggle) sfxToggle.checked = Boolean(cfg.sfxEnabled);
        if (muteButton) {
            muteButton.classList.toggle("is-muted", isMuted);
            muteButton.setAttribute("aria-pressed", isMuted ? "true" : "false");
            muteButton.textContent = isMuted ? "🔇 UNMUTE ALL" : "🔊 MUTE ALL";
        }
        if (topMuteButton) {
            const label = isMuted ? "Unmute audio" : "Mute audio";
            topMuteButton.classList.toggle("is-muted", isMuted);
            topMuteButton.setAttribute("aria-pressed", isMuted ? "true" : "false");
            topMuteButton.setAttribute("aria-label", label);
            topMuteButton.title = label;
        }
        if (topMuteIcon) {
            topMuteIcon.src = isMuted ? SOUND_OFF_ICON : SOUND_ON_ICON;
        }
    }

    if (masterSlider) {
        masterSlider.addEventListener("input", () => {
            if (!window.PinkyAudio) return;
            window.PinkyAudio.setMasterVolume(Number(masterSlider.value) / 100);
            syncAudioSettingsUI();
        });
        masterSlider.addEventListener("change", () => audioSfx("button_click"));
    }

    if (musicSlider) {
        musicSlider.addEventListener("input", () => {
            if (!window.PinkyAudio) return;
            window.PinkyAudio.setMusicVolume(Number(musicSlider.value) / 100);
            syncAudioSettingsUI();
        });
    }

    if (sfxSlider) {
        sfxSlider.addEventListener("input", () => {
            if (!window.PinkyAudio) return;
            window.PinkyAudio.setSFXVolume(Number(sfxSlider.value) / 100);
            syncAudioSettingsUI();
        });
        sfxSlider.addEventListener("change", () => audioSfx("button_click"));
    }

    if (musicToggle) {
        musicToggle.addEventListener("change", () => {
            if (!window.PinkyAudio) return;
            window.PinkyAudio.setMusicEnabled(musicToggle.checked);
            syncAudioSettingsUI();
            audioSfx("button_click");
        });
    }

    if (sfxToggle) {
        sfxToggle.addEventListener("change", () => {
            if (!window.PinkyAudio) return;
            window.PinkyAudio.setSFXEnabled(sfxToggle.checked);
            syncAudioSettingsUI();
            if (sfxToggle.checked) audioSfx("button_click");
        });
    }

    function handleMuteToggleClick() {
        if (!window.PinkyAudio) return;
        const muted = window.PinkyAudio.toggleMute();
        syncAudioSettingsUI();
        if (!muted) audioSfx("button_click");
    }

    if (muteButton) {
        muteButton.addEventListener("click", handleMuteToggleClick);
    }

    if (topMuteButton) {
        topMuteButton.addEventListener("click", handleMuteToggleClick);
    }

    syncAudioSettingsUI();

    // Queue home music at faster upbeat arcade tempo for first user interaction (autoplay-safe).
    const activeInitialScreen = screens.find(screen => screen.classList.contains("active"));
    if (!activeInitialScreen || activeInitialScreen.id === "homeScreen") {
        audioMusic("home_theme", true, 550, HOME_MUSIC_RATE);
    }

    // Initialize aria-hidden attributes cleanly across all screens.
    screens.forEach(screen => {
        screen.setAttribute(
            "aria-hidden",
            screen.classList.contains("active") ? "false" : "true"
        );
    });

})();
