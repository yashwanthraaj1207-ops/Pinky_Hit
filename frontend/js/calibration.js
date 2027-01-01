// ============================================
// PINKY HIT - PLAYER CALIBRATION & PROFILE CONTROLLER
// Integrates player model checks on PLAY, automatic 11x1000
// hand gesture calibration, recalibration / append mode,
// and automated ML training progress & results.
// ============================================

window.PinkyCalibration = (() => {

    const STORAGE_ACTIVE_KEY = "pinky_hit_player_profile_v1";
    const STORAGE_RECENT_KEY = "pinky_hit_recent_players_v1";
    const MAX_RECENT_PLAYERS = 6;
    const DEFAULT_FRESH_SAMPLES = 1000;

    const GESTURE_GUIDES = {
        1: { label: "1", title: "Gesture 1", hint: "Raise 1 finger (index) clearly inside the guide." },
        2: { label: "2", title: "Gesture 2", hint: "Raise 2 fingers (index + middle) clearly." },
        3: { label: "3", title: "Gesture 3", hint: "Raise 3 fingers (middle + ring + pinky) clearly." },
        4: { label: "4", title: "Gesture 4", hint: "Raise 4 fingers (thumb tucked) clearly." },
        5: { label: "5", title: "Gesture 5", hint: "Open palm with all 5 fingers clearly visible." },
        6: { label: "6", title: "Gesture 6", hint: "Show your 6 sign (thumb extended, fingers curled)." },
        7: { label: "7", title: "Gesture 7", hint: "Show your personal 1-hand gesture for 7." },
        8: { label: "8", title: "Gesture 8", hint: "Show your personal 1-hand gesture for 8." },
        9: { label: "9", title: "Gesture 9", hint: "Show your personal 1-hand gesture for 9." },
        10: { label: "10", title: "Gesture 10", hint: "Show your personal 1-hand gesture for 10." },
        11: { label: "Dot", title: "Dot Gesture", hint: "Show your Dot gesture clearly inside the guide." }
    };

    const VALID_GESTURES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
    const RESERVED_IDS = new Set([
        "default", "shared", "global", "con", "prn", "aux", "nul",
        "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
        "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9"
    ]);

    let activePlayer = null;         // { player_id, player_name }
    let playerStatus = null;         // latest player_model_status payload
    let useDefaultModel = false;
    let calMode = "fresh";           // "fresh" | "append"
    let appendSelected = new Set(VALID_GESTURES);
    let appendCountPerGesture = 250;
    let calPhase = "idle";           // idle | collecting | transition | paused | training | complete
    let awaitingPlayCheck = false;
    let waitingModalSubmit = false;
    let lastTrainingResult = null;
    let lastGestureCounts = {};
    let currentTargets = VALID_GESTURES.slice();

    const $ = id => document.getElementById(id);

    function notify(message) {
        document.dispatchEvent(new CustomEvent("pinky-notify", { detail: { message } }));
    }

    function navigate(screenId) {
        document.dispatchEvent(new CustomEvent("navigate", { detail: screenId }));
    }

    function audioSfx(name) {
        if (window.PinkyAudio && typeof window.PinkyAudio.playSound === "function") {
            window.PinkyAudio.playSound(name);
        }
    }

    function sanitizePlayerId(rawName) {
        const cleaned = String(rawName || "")
            .trim()
            .replace(/[^a-zA-Z0-9_-]+/g, "_")
            .replace(/^[_-]+|[_-]+$/g, "")
            .slice(0, 48)
            .toLowerCase();
        if (!cleaned || RESERVED_IDS.has(cleaned)) {
            return null;
        }
        return cleaned;
    }

    function formatPct(value) {
        if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
        return `${(Number(value) * 100).toFixed(1)}%`;
    }

    function formatGestureLabel(g) {
        return Number(g) === 11 ? "Dot" : String(g);
    }

    // ----------------------------------------
    // LOCALSTORAGE PROFILE PERSISTENCE
    // ----------------------------------------

    function loadActiveProfile() {
        try {
            const raw = window.localStorage.getItem(STORAGE_ACTIVE_KEY);
            if (!raw) return null;
            const parsed = JSON.parse(raw);
            if (parsed && typeof parsed.player_id === "string" && sanitizePlayerId(parsed.player_id)) {
                return {
                    player_id: parsed.player_id,
                    player_name: String(parsed.player_name || parsed.player_id).slice(0, 48)
                };
            }
        } catch {
            // Ignore storage errors.
        }
        return null;
    }

    function loadRecentProfiles() {
        try {
            const raw = window.localStorage.getItem(STORAGE_RECENT_KEY);
            if (!raw) return [];
            const parsed = JSON.parse(raw);
            return Array.isArray(parsed)
                ? parsed.filter(item => item && typeof item.player_id === "string")
                : [];
        } catch {
            return [];
        }
    }

    function saveActiveProfile(profile) {
        activePlayer = profile;
        try {
            if (profile) {
                window.localStorage.setItem(STORAGE_ACTIVE_KEY, JSON.stringify(profile));
                const recent = loadRecentProfiles().filter(p => p.player_id !== profile.player_id);
                recent.unshift(profile);
                window.localStorage.setItem(
                    STORAGE_RECENT_KEY,
                    JSON.stringify(recent.slice(0, MAX_RECENT_PLAYERS))
                );
            } else {
                window.localStorage.removeItem(STORAGE_ACTIVE_KEY);
            }
        } catch {
            // Ignore storage errors.
        }
    }

    // ----------------------------------------
    // UI RENDER HELPERS
    // ----------------------------------------

    function renderSetupBanner() {
        const banner = $("setupPlayerBanner");
        if (!banner) return;

        const nameEl = $("setupPlayerName");
        const pillEl = $("setupModelPill");
        const detailEl = $("setupModelDetail");
        const recalBtn = $("setupRecalibrateBtn");

        const displayName = activePlayer ? activePlayer.player_name : "Guest Player";
        if (nameEl) nameEl.textContent = displayName;

        const hasPersonal = Boolean(playerStatus && playerStatus.has_model && !useDefaultModel);
        if (hasPersonal && playerStatus.model_info) {
            const info = playerStatus.model_info;
            if (pillEl) {
                pillEl.textContent = "PERSONALISED KNN";
                pillEl.classList.remove("is-default");
            }
            if (detailEl) {
                const algo = info.selected_model_name || "KNN";
                const acc = formatPct(info.accuracy);
                const samples = info.total_samples ? `${Number(info.total_samples).toLocaleString()} samples` : "Ready";
                detailEl.textContent = `${algo} · ${acc} accuracy · ${samples}`;
            }
            if (recalBtn) recalBtn.textContent = "⟳ RECALIBRATE";
        } else {
            if (pillEl) {
                pillEl.textContent = "DEFAULT KNN";
                pillEl.classList.add("is-default");
            }
            if (detailEl) {
                detailEl.textContent = activePlayer
                    ? "Using baseline KNN model — calibrate for best accuracy"
                    : "Choose a player profile to calibrate your own KNN model";
            }
            if (recalBtn) recalBtn.textContent = "✦ CALIBRATE";
        }
    }

    function renderRecentProfiles() {
        const wrap = $("recentPlayersWrap");
        const container = $("recentPlayerChips");
        if (!wrap || !container) return;

        const recent = loadRecentProfiles();
        container.textContent = "";
        if (!recent.length) {
            wrap.classList.add("is-hidden");
            return;
        }
        wrap.classList.remove("is-hidden");
        recent.forEach(profile => {
            const chip = document.createElement("button");
            chip.type = "button";
            chip.className = "recent-player-chip";
            chip.textContent = profile.player_name || profile.player_id;
            chip.addEventListener("click", () => {
                const input = $("playerNameInput");
                if (input) input.value = profile.player_name || profile.player_id;
                submitPlayerIdentity(profile.player_id, profile.player_name || profile.player_id);
            });
            container.appendChild(chip);
        });
    }

    function openPlayerModal(context = "play") {
        const modal = $("playerProfileModal");
        const input = $("playerNameInput");
        if (!modal) return;
        waitingModalSubmit = true;
        awaitingPlayCheck = (context === "play");
        renderRecentProfiles();
        if (input) {
            input.value = activePlayer ? activePlayer.player_name : "";
        }
        modal.classList.add("is-open");
        modal.setAttribute("aria-hidden", "false");
        if (input) {
            window.setTimeout(() => input.focus(), 50);
        }
    }

    function closePlayerModal() {
        const modal = $("playerProfileModal");
        if (!modal) return;
        waitingModalSubmit = false;
        modal.classList.remove("is-open");
        modal.setAttribute("aria-hidden", "true");
    }

    function renderGestureGrid(activeGesture = null) {
        const grid = $("calGestureGrid");
        if (!grid) return;
        grid.textContent = "";

        const targetPerGesture = calMode === "append"
            ? Number(appendCountPerGesture)
            : DEFAULT_FRESH_SAMPLES;

        VALID_GESTURES.forEach(gesture => {
            const chip = document.createElement("button");
            chip.type = "button";
            chip.className = "cal-gesture-chip";

            const isTargeted = calMode === "fresh" || appendSelected.has(gesture);
            const count = Number(lastGestureCounts[String(gesture)] || 0);
            const isDone = isTargeted && count >= targetPerGesture && (calPhase === "collecting" || calPhase === "transition" || calPhase === "paused" || calPhase === "training" || calPhase === "complete");
            const isActive = Number(activeGesture) === gesture && (calPhase === "collecting" || calPhase === "transition" || calPhase === "paused");

            if (!isTargeted) {
                chip.classList.add("is-disabled");
            } else if (isActive) {
                chip.classList.add("is-active");
            } else if (isDone) {
                chip.classList.add("is-done");
            } else if (calMode === "append" && appendSelected.has(gesture)) {
                chip.classList.add("is-selected");
            }

            const labelSpan = document.createElement("span");
            labelSpan.textContent = formatGestureLabel(gesture);
            const countSmall = document.createElement("small");
            countSmall.textContent = isTargeted ? `${count}` : "skip";
            chip.appendChild(labelSpan);
            chip.appendChild(countSmall);

            chip.disabled = (calPhase !== "idle" || calMode !== "append");
            chip.addEventListener("click", () => {
                if (calPhase !== "idle" || calMode !== "append") return;
                if (appendSelected.has(gesture)) {
                    if (appendSelected.size === 1) {
                        notify("Select at least one gesture for additional samples.");
                        return;
                    }
                    appendSelected.delete(gesture);
                } else {
                    appendSelected.add(gesture);
                }
                renderGestureGrid(null);
                updateOverallTargetText();
            });

            grid.appendChild(chip);
        });
    }

    function updateOverallTargetText() {
        const totalEl = $("calOverallText");
        const countEl = $("calGestureProgressText");
        const targetPer = calMode === "append" ? Number(appendCountPerGesture) : DEFAULT_FRESH_SAMPLES;
        const nGestures = calMode === "append" ? appendSelected.size : 11;
        if (calPhase === "idle") {
            if (totalEl) totalEl.textContent = `0 / ${(nGestures * targetPer).toLocaleString()}`;
            if (countEl) countEl.textContent = `0 / ${targetPer.toLocaleString()}`;
        }
    }

    function setGuideBanner(message, status = "idle") {
        const banner = $("calGuidanceBanner");
        const text = $("calGuidanceText");
        if (banner) {
            banner.classList.remove("is-ok", "is-warn", "is-error");
            if (status === "ok") banner.classList.add("is-ok");
            else if (status === "warn") banner.classList.add("is-warn");
            else if (status === "error") banner.classList.add("is-error");
        }
        if (text && message) text.textContent = message;
    }

    function syncCalModeControls() {
        const freshTab = $("calModeFreshBtn");
        const appendTab = $("calModeAppendBtn");
        const appendRow = $("calAppendOptions");
        const hasDataset = Boolean(playerStatus && playerStatus.has_dataset);

        if (freshTab) freshTab.classList.toggle("is-active", calMode === "fresh");
        if (appendTab) {
            appendTab.classList.toggle("is-active", calMode === "append");
            appendTab.disabled = !hasDataset || calPhase !== "idle";
            appendTab.title = hasDataset
                ? "Collect additional samples and retrain"
                : "Complete a full calibration first to unlock adding samples";
        }
        if (freshTab) freshTab.disabled = calPhase !== "idle";
        if (appendRow) appendRow.classList.toggle("is-hidden", calMode !== "append");

        const modeBadge = $("calModeBadge");
        if (modeBadge) {
            if (calMode === "append") {
                modeBadge.textContent = "ADD NEW SAMPLES & RECALIBRATE KNN";
            } else if (playerStatus && playerStatus.has_model) {
                modeBadge.textContent = "FULL KNN RECALIBRATION (11 × 1,000)";
            } else {
                modeBadge.textContent = "NEW PLAYER KNN CALIBRATION (11 × 1,000)";
            }
        }
        const playerChip = $("calPlayerName");
        if (playerChip) playerChip.textContent = activePlayer ? activePlayer.player_name : "New Player";
    }

    function syncActionButtons() {
        const startBtn = $("calStartBtn");
        const pauseBtn = $("calPauseBtn");
        const retryBtn = $("calRetryBtn");
        const skipBreakBtn = $("calSkipBreakBtn");
        const cancelBtn = $("calCancelBtn");

        const isIdle = calPhase === "idle";
        const isCollecting = calPhase === "collecting";
        const isTransition = calPhase === "transition";
        const isPaused = calPhase === "paused";
        const isTraining = calPhase === "training";

        if (startBtn) startBtn.classList.toggle("is-hidden", !isIdle);
        if (pauseBtn) {
            pauseBtn.classList.toggle("is-hidden", !(isCollecting || isTransition || isPaused));
            pauseBtn.textContent = isPaused ? "▶ RESUME" : "⏸ PAUSE";
        }
        if (retryBtn) retryBtn.classList.toggle("is-hidden", !(isCollecting || isPaused));
        if (skipBreakBtn) skipBreakBtn.classList.toggle("is-hidden", !isTransition);
        if (cancelBtn) cancelBtn.disabled = isTraining;

        const trainingPanel = $("calTrainingPanel");
        const resultsPanel = $("calResultsPanel");
        const mainGrid = $("calMainGrid");

        if (trainingPanel) trainingPanel.classList.toggle("is-hidden", !isTraining);
        if (resultsPanel) resultsPanel.classList.toggle("is-hidden", calPhase !== "complete");
        if (mainGrid) mainGrid.classList.toggle("is-hidden", calPhase === "complete");
    }

    function prepareCalibrationScreen(preferredMode = null) {
        calPhase = "idle";
        lastGestureCounts = {};
        lastTrainingResult = null;
        if (preferredMode === "append" && playerStatus && playerStatus.has_dataset) {
            calMode = "append";
        } else {
            calMode = "fresh";
        }
        appendSelected = new Set(VALID_GESTURES);
        const guide = GESTURE_GUIDES[1];
        const badge = $("calTargetBadge");
        if (badge) {
            badge.textContent = guide.label;
            badge.classList.remove("is-dot");
        }
        if ($("calTargetTitle")) $("calTargetTitle").textContent = guide.title;
        if ($("calTargetHint")) $("calTargetHint").textContent = guide.hint;
        if ($("calGestureFill")) $("calGestureFill").style.width = "0%";
        if ($("calOverallFill")) $("calOverallFill").style.width = "0%";
        if ($("calDiversityFill")) $("calDiversityFill").style.width = "0%";
        if ($("calDiversityText")) $("calDiversityText").textContent = "0%";

        setGuideBanner("Click START CALIBRATION and position your hand inside the guide box.", "idle");
        syncCalModeControls();
        syncActionButtons();
        renderGestureGrid(null);
        updateOverallTargetText();
    }

    // ----------------------------------------
    // BACKEND INTERACTION
    // ----------------------------------------

    async function ensureConnected() {
        if (window.GameSocket && window.GameSocket.connected) return true;
        if (
            window.GameSocket &&
            typeof window.GameSocket.isConfigured === "function" &&
            !window.GameSocket.isConfigured()
        ) {
            notify("Backend URL not configured. Set BACKEND_WS_URL in Vercel.");
            return false;
        }
        notify("Connecting to backend...");
        try {
            await window.GameSocket.connect();
            return true;
        } catch {
            audioSfx("button_disabled");
            notify("Python backend is not connected!");
            return false;
        }
    }

    async function submitPlayerIdentity(explicitId, explicitName) {
        const nameInput = $("playerNameInput");
        const rawName = (explicitName !== undefined ? explicitName : (nameInput ? nameInput.value : "")).trim();
        const pid = explicitId ? sanitizePlayerId(explicitId) : sanitizePlayerId(rawName);
        if (!pid) {
            audioSfx("button_disabled");
            notify("Enter a valid player name (letters, numbers, spaces, - or _).");
            return;
        }
        const profile = { player_id: pid, player_name: rawName || pid };
        saveActiveProfile(profile);
        useDefaultModel = false;
        closePlayerModal();

        const connected = await ensureConnected();
        if (!connected) return;

        window.GameSocket.emit("check_player_model", {
            player_id: profile.player_id,
            player_name: profile.player_name
        });
    }

    async function handlePlayClick() {
        activePlayer = activePlayer || loadActiveProfile();
        if (!activePlayer) {
            openPlayerModal("play");
            return;
        }
        const connected = await ensureConnected();
        if (!connected) return;

        awaitingPlayCheck = true;
        useDefaultModel = false;
        window.GameSocket.emit("check_player_model", {
            player_id: activePlayer.player_id,
            player_name: activePlayer.player_name
        });
    }

    function openRecalibrate(preferredMode = null) {
        if (!activePlayer) {
            openPlayerModal("play");
            return;
        }
        prepareCalibrationScreen(preferredMode);
        navigate("calibrationScreen");
    }

    function useDefaultAndSetup() {
        useDefaultModel = true;
        if (calPhase !== "idle") {
            cancelCalibration(false);
        }
        renderSetupBanner();
        navigate("setupScreen");
        notify("Using default baseline KNN model. You can calibrate anytime from Setup.");
    }

    function getCalibrationCameraTargets() {
        const placeholder = $("calCameraPlaceholder");
        const spans = placeholder ? placeholder.querySelectorAll("span") : [];
        return {
            videoElement: $("calCameraVideo"),
            overlayCanvas: $("calCameraOverlay"),
            viewportElement: $("calCameraViewport"),
            statusElement: $("calFeedStatus"),
            placeholderTextElement: spans.length > 1 ? spans[1] : null,
            placeholderHintElement: placeholder ? placeholder.querySelector("small") : null
        };
    }

    async function startCalibration() {
        if (calPhase !== "idle") return;
        if (!activePlayer) {
            openPlayerModal("play");
            return;
        }
        const connected = await ensureConnected();
        if (!connected) return;

        const targetPerGesture = calMode === "append"
            ? Number(appendCountPerGesture)
            : DEFAULT_FRESH_SAMPLES;
        const targetGestures = calMode === "append"
            ? Array.from(appendSelected).sort((a, b) => a - b)
            : VALID_GESTURES.slice();
        currentTargets = targetGestures;

        try {
            await window.PinkyCamera.startCalibrationCamera(getCalibrationCameraTargets());
        } catch (err) {
            notify(err && err.message ? err.message : "Camera permission denied.");
            return;
        }

        const emitted = window.GameSocket.emit("start_calibration", {
            player_id: activePlayer.player_id,
            player_name: activePlayer.player_name,
            calibration_mode: calMode,
            target_per_gesture: targetPerGesture,
            target_gestures: targetGestures
        });
        if (!emitted) {
            window.PinkyCamera.stopCalibrationCamera("CAMERA STOPPED");
            notify("Unable to start calibration. Check backend connection.");
            return;
        }
        audioSfx("play_button");
        calPhase = "collecting";
        syncCalModeControls();
        syncActionButtons();
    }

    function togglePauseCalibration() {
        if (calPhase === "paused") {
            window.GameSocket.emit("resume_calibration");
        } else if (calPhase === "collecting" || calPhase === "transition") {
            window.GameSocket.emit("pause_calibration");
        }
    }

    function retryCurrentGesture() {
        if (calPhase === "collecting" || calPhase === "paused") {
            audioSfx("button_click");
            window.GameSocket.emit("retry_calibration_gesture");
        }
    }

    function skipTransition() {
        if (calPhase === "transition") {
            audioSfx("button_click");
            window.GameSocket.emit("skip_calibration_transition");
        }
    }

    function cancelCalibration(returnToPrev = true) {
        if (window.GameSocket && window.GameSocket.connected && calPhase !== "idle" && calPhase !== "training" && calPhase !== "complete") {
            window.GameSocket.emit("cancel_calibration");
        }
        if (window.PinkyCamera && typeof window.PinkyCamera.stopCalibrationCamera === "function") {
            window.PinkyCamera.stopCalibrationCamera("CAMERA STOPPED");
        }
        prepareCalibrationScreen(null);
        if (returnToPrev) {
            if (playerStatus && playerStatus.has_model) {
                navigate("setupScreen");
            } else {
                navigate("homeScreen");
            }
        }
    }

    function renderTrainingProgress(payload) {
        calPhase = "training";
        syncActionButtons();

        const pct = Math.max(0, Math.min(100, Number(payload.percent || 0)));
        if ($("calTrainingFill")) $("calTrainingFill").style.width = `${pct}%`;
        if ($("calTrainingPct")) $("calTrainingPct").textContent = `${pct}%`;
        if ($("calTrainingMessage")) {
            $("calTrainingMessage").textContent = payload.message || "Training personalised KNN model...";
        }

        const stageOrder = ["validating", "preprocessing", "training", "evaluating", "saving", "complete"];
        const idx = stageOrder.indexOf(payload.stage || "validating");
        const mapping = [
            { id: "calStageValidate", doneAfter: 1, activeAt: [0, 1] },
            { id: "calStageTrain", doneAfter: 2, activeAt: [2] },
            { id: "calStageEvaluate", doneAfter: 3, activeAt: [3] },
            { id: "calStageSave", doneAfter: 5, activeAt: [4] }
        ];
        mapping.forEach(item => {
            const el = $(item.id);
            if (!el) return;
            el.classList.remove("is-active", "is-done");
            if (idx > item.doneAfter || payload.stage === "complete") {
                el.classList.add("is-done");
            } else if (item.activeAt.includes(idx)) {
                el.classList.add("is-active");
            }
        });
    }

    function renderCalibrationResults(result) {
        calPhase = "complete";
        lastTrainingResult = result;
        useDefaultModel = false;
        if (result.player_info) {
            playerStatus = result.player_info;
            renderSetupBanner();
        }
        if (window.PinkyCamera && typeof window.PinkyCamera.stopCalibrationCamera === "function") {
            window.PinkyCamera.stopCalibrationCamera("COMPLETE");
        }
        syncActionButtons();

        const metrics = result.metrics || {};
        if ($("calWinnerAlgo")) $("calWinnerAlgo").textContent = result.selected_model_name || "—";
        if ($("calWinnerAcc")) $("calWinnerAcc").textContent = formatPct(metrics.test_accuracy);
        if ($("calWinnerF1")) $("calWinnerF1").textContent = formatPct(metrics.macro_f1);
        if ($("calWinnerSamples")) {
            $("calWinnerSamples").textContent = Number(result.unique_samples || result.total_samples || 0).toLocaleString();
        }

        const compareEl = $("calComparisonNote");
        if (compareEl) {
            if (result.previous_model_score !== null && result.previous_model_score !== undefined) {
                const prev = formatPct(result.previous_model_score);
                const curr = formatPct(metrics.macro_f1);
                compareEl.textContent = result.improved
                    ? `Updated from previous F1 ${prev} → ${curr}. Your personalised KNN model is saved and ready!`
                    : `Previous F1 ${prev} · New F1 ${curr}. Updated personalised KNN model saved.`;
                compareEl.classList.remove("is-hidden");
            } else {
                compareEl.textContent = "Your personalised KNN model and preprocessing pipeline are saved separately for your profile.";
                compareEl.classList.remove("is-hidden");
            }
        }

        const list = $("calModelLeaderboard");
        if (list) {
            list.textContent = "";
            const rows = Array.isArray(result.all_model_results) ? result.all_model_results : [];
            rows.forEach(item => {
                const row = document.createElement("div");
                const isWinner = item.name === result.selected_model_name;
                row.className = `cal-model-row${isWinner ? " is-winner" : ""}`;

                const nameEl = document.createElement("span");
                nameEl.textContent = isWinner ? `★ ${item.name}` : item.name;

                const track = document.createElement("div");
                track.className = "cal-progress-track is-slim";
                const fill = document.createElement("div");
                fill.className = `cal-progress-fill${isWinner ? "" : " is-diversity"}`;
                fill.style.width = `${Math.max(0, Math.min(100, Number(item.macro_f1 || 0) * 100)).toFixed(1)}%`;
                track.appendChild(fill);

                const meta = document.createElement("span");
                meta.className = "cal-model-meta";
                meta.textContent = `F1 ${formatPct(item.macro_f1)} · Acc ${formatPct(item.test_accuracy)}`;

                row.appendChild(nameEl);
                row.appendChild(track);
                row.appendChild(meta);
                list.appendChild(row);
            });
        }
    }

    function applyCalibrationState(state) {
        if (!state || typeof state !== "object") return;
        lastGestureCounts = state.gesture_counts || lastGestureCounts;

        if (state.status === "ready_to_train") {
            calPhase = "training";
            if (window.PinkyCamera && typeof window.PinkyCamera.stopCalibrationCamera === "function") {
                window.PinkyCamera.stopCalibrationCamera("TRAINING KNN");
            }
            renderTrainingProgress({
                stage: "validating",
                percent: 5,
                message: state.guidance_message || "Starting validation & KNN training..."
            });
            return;
        }

        if (state.status === "collecting" || state.status === "transition" || state.status === "paused") {
            calPhase = state.status;
        } else if (state.status === "cancelled") {
            calPhase = "idle";
        }

        const badge = $("calTargetBadge");
        const label = state.current_gesture_label || "—";
        if (badge) {
            badge.textContent = label;
            badge.classList.toggle("is-dot", label === "Dot");
        }
        if ($("calTargetTitle")) {
            $("calTargetTitle").textContent = state.current_gesture_title || "Calibration";
        }
        if ($("calTargetHint")) {
            $("calTargetHint").textContent = state.current_gesture_hint || "";
        }

        const curCount = Number(state.current_count || 0);
        const curTarget = Number(state.target_per_gesture || DEFAULT_FRESH_SAMPLES);
        const curPct = Math.min(100, (curCount / Math.max(1, curTarget)) * 100);
        if ($("calGestureFill")) $("calGestureFill").style.width = `${curPct.toFixed(1)}%`;
        if ($("calGestureProgressText")) {
            $("calGestureProgressText").textContent = `${curCount.toLocaleString()} / ${curTarget.toLocaleString()}`;
        }

        const totalCount = Number(state.total_collected || 0);
        const totalTarget = Number(state.total_target || (currentTargets.length * curTarget));
        const totalPct = Math.min(100, (totalCount / Math.max(1, totalTarget)) * 100);
        if ($("calOverallFill")) $("calOverallFill").style.width = `${totalPct.toFixed(1)}%`;
        if ($("calOverallText")) {
            $("calOverallText").textContent = `${totalCount.toLocaleString()} / ${totalTarget.toLocaleString()}`;
        }

        const divPct = Math.round(Math.max(0, Math.min(1, Number(state.diversity_score || 0))) * 100);
        if ($("calDiversityFill")) $("calDiversityFill").style.width = `${divPct}%`;
        if ($("calDiversityText")) $("calDiversityText").textContent = `${divPct}%`;

        setGuideBanner(state.guidance_message || "", state.guide_status || "idle");
        renderGestureGrid(state.current_gesture);
        syncActionButtons();

        if (window.PinkyCamera && typeof window.PinkyCamera.notifyCalibrationState === "function") {
            window.PinkyCamera.notifyCalibrationState(state);
        }
    }

    // ----------------------------------------
    // WEBSOCKET LISTENERS
    // ----------------------------------------

    function bindSocketListeners() {
        if (!window.GameSocket) return;

        window.GameSocket.on("player_model_status", message => {
            const data = message && message.data ? message.data : {};
            playerStatus = data;
            if (activePlayer && data.player_id === activePlayer.player_id && data.player_name) {
                activePlayer.player_name = data.player_name;
                saveActiveProfile(activePlayer);
            }
            renderSetupBanner();
            syncCalModeControls();

            if (awaitingPlayCheck) {
                awaitingPlayCheck = false;
                if (data.has_model) {
                    useDefaultModel = false;
                    navigate("setupScreen");
                    const acc = data.model_info && data.model_info.accuracy !== undefined
                        ? ` (${formatPct(data.model_info.accuracy)})`
                        : "";
                    notify(`Welcome back, ${activePlayer ? activePlayer.player_name : data.player_id}! Personalised KNN model loaded${acc}.`);
                } else {
                    prepareCalibrationScreen("fresh");
                    navigate("calibrationScreen");
                    notify(`Welcome, ${activePlayer ? activePlayer.player_name : data.player_id}! Let's calibrate your hand gestures first.`);
                }
            }
        });

        window.GameSocket.on("calibration_started", message => {
            applyCalibrationState(message.data || {});
        });

        window.GameSocket.on("calibration_state", message => {
            applyCalibrationState(message.data || {});
        });

        window.GameSocket.on("calibration_training_progress", message => {
            renderTrainingProgress(message.data || {});
        });

        window.GameSocket.on("calibration_completed", message => {
            audioSfx("gesture_confirmed");
            renderCalibrationResults(message.data || {});
            notify("Personalised KNN gesture model trained and saved!");
        });

        window.GameSocket.on("calibration_error", message => {
            audioSfx("button_disabled");
            if (window.PinkyCamera && typeof window.PinkyCamera.stopCalibrationCamera === "function") {
                window.PinkyCamera.stopCalibrationCamera("ERROR");
            }
            calPhase = "idle";
            syncActionButtons();
            setGuideBanner(message.message || "KNN model training failed. Please retry calibration.", "error");
            notify(message.message || "KNN model training failed.");
        });

        window.GameSocket.on("calibration_cancelled", () => {
            if (window.PinkyCamera && typeof window.PinkyCamera.stopCalibrationCamera === "function") {
                window.PinkyCamera.stopCalibrationCamera("CAMERA STOPPED");
            }
        });
    }

    // ----------------------------------------
    // DOM INITIALIZATION
    // ----------------------------------------

    function init() {
        activePlayer = loadActiveProfile();
        renderSetupBanner();
        bindSocketListeners();

        const modalForm = $("playerProfileForm");
        if (modalForm) {
            modalForm.addEventListener("submit", event => {
                event.preventDefault();
                submitPlayerIdentity();
            });
        }
        const modalCloseBtn = $("playerModalCancelBtn");
        if (modalCloseBtn) modalCloseBtn.addEventListener("click", closePlayerModal);

        const switchBtns = [$("setupSwitchPlayerBtn"), $("calSwitchPlayerBtn")];
        switchBtns.forEach(btn => {
            if (btn) btn.addEventListener("click", () => {
                audioSfx("button_click");
                if (calPhase !== "idle" && calPhase !== "complete" && calPhase !== "training") {
                    cancelCalibration(false);
                }
                openPlayerModal("play");
            });
        });

        const recalBtn = $("setupRecalibrateBtn");
        if (recalBtn) {
            recalBtn.addEventListener("click", () => {
                audioSfx("button_click");
                openRecalibrate(playerStatus && playerStatus.has_dataset ? "fresh" : null);
            });
        }

        const freshTab = $("calModeFreshBtn");
        const appendTab = $("calModeAppendBtn");
        const appendCountSel = $("calAppendCount");
        if (freshTab) {
            freshTab.addEventListener("click", () => {
                if (calPhase !== "idle") return;
                calMode = "fresh";
                syncCalModeControls();
                renderGestureGrid(null);
                updateOverallTargetText();
            });
        }
        if (appendTab) {
            appendTab.addEventListener("click", () => {
                if (calPhase !== "idle" || appendTab.disabled) return;
                calMode = "append";
                syncCalModeControls();
                renderGestureGrid(null);
                updateOverallTargetText();
            });
        }
        if (appendCountSel) {
            appendCountSel.addEventListener("change", () => {
                appendCountPerGesture = Number(appendCountSel.value) || 250;
                renderGestureGrid(null);
                updateOverallTargetText();
            });
        }

        if ($("calStartBtn")) $("calStartBtn").addEventListener("click", startCalibration);
        if ($("calPauseBtn")) $("calPauseBtn").addEventListener("click", togglePauseCalibration);
        if ($("calRetryBtn")) $("calRetryBtn").addEventListener("click", retryCurrentGesture);
        if ($("calSkipBreakBtn")) $("calSkipBreakBtn").addEventListener("click", skipTransition);
        if ($("calCancelBtn")) $("calCancelBtn").addEventListener("click", () => {
            audioSfx("button_back");
            cancelCalibration(true);
        });
        if ($("calBackHomeBtn")) $("calBackHomeBtn").addEventListener("click", () => {
            audioSfx("button_back");
            cancelCalibration(false);
            navigate("homeScreen");
        });
        if ($("calUseDefaultBtn")) $("calUseDefaultBtn").addEventListener("click", () => {
            audioSfx("button_click");
            useDefaultAndSetup();
        });
        if ($("calPlayWithModelBtn")) $("calPlayWithModelBtn").addEventListener("click", () => {
            audioSfx("play_button");
            renderSetupBanner();
            navigate("setupScreen");
        });
        if ($("calRecalibrateAgainBtn")) $("calRecalibrateAgainBtn").addEventListener("click", () => {
            audioSfx("button_click");
            prepareCalibrationScreen("append");
        });
    }

    function onScreenChange(screenId) {
        if (screenId !== "calibrationScreen" && window.PinkyCamera && window.PinkyCamera.isCalibrationMode && window.PinkyCamera.isCalibrationMode()) {
            if (calPhase !== "training") {
                cancelCalibration(false);
            }
        }
        if (screenId === "setupScreen") {
            renderSetupBanner();
        }
    }

    function getActivePlayerContext() {
        activePlayer = activePlayer || loadActiveProfile();
        return {
            player_id: activePlayer ? activePlayer.player_id : null,
            player_name: activePlayer ? activePlayer.player_name : null,
            has_model: Boolean(playerStatus && playerStatus.has_model),
            use_default_model: Boolean(useDefaultModel),
            model_info: playerStatus ? playerStatus.model_info : null
        };
    }

    document.addEventListener("DOMContentLoaded", init);

    return {
        handlePlayClick,
        openPlayerModal,
        openRecalibrate,
        onScreenChange,
        getActivePlayerContext,
        renderSetupBanner
    };
})();
