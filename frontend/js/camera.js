window.PinkyCamera = (() => {
    const HAND_CONNECTIONS = [
        [0, 1], [1, 2], [2, 3], [3, 4],
        [0, 5], [5, 6], [6, 7], [7, 8],
        [5, 9], [9, 10], [10, 11], [11, 12],
        [9, 13], [13, 14], [14, 15], [15, 16],
        [13, 17], [17, 18], [18, 19], [19, 20],
        [0, 17]
    ];

    let videoElement = null;
    let overlayCanvas = null;
    let overlayCtx = null;
    let imageElement = null;
    let statusElement = null;
    let viewportElement = null;
    let gestureMessageElement = null;
    let placeholderTextElement = null;
    let placeholderHintElement = null;

    let captureCanvas = null;
    let captureCtx = null;
    let mediaStream = null;
    let captureTimer = null;
    let statusTimer = null;

    let streamActive = false;
    let browserCameraActive = false;
    let localStreamMode = false;
    let calibrationMode = false;
    let calTargets = null;
    let gameplayTargets = null;
    let frameInFlight = false;
    let frameSentAt = 0;
    let lastFrameAt = 0;
    let wasLive = false;
    let cameraDiagnosticsLogged = false;
    let lastSentLayout = null;
    let lastCalibrationGuideState = null;

    const TARGET_ASPECT = 16 / 9;

    const getConfig = () => window.PinkyConfig || {
        CAMERA_FPS: 8,
        CALIBRATION_FPS: 20,
        JPEG_QUALITY: 0.85,
        MAX_FRAME_WIDTH: 640
    };

    function playAudio(key) {
        if (window.PinkyAudio && typeof window.PinkyAudio.playSound === "function") {
            window.PinkyAudio.playSound(key);
        }
    }

    function setStatus(label, isLive = false) {
        if (!statusElement) return;
        statusElement.textContent = label;
        statusElement.classList.toggle("camera-live", Boolean(isLive));
    }

    function setPlaceholder(title, hint = "") {
        if (placeholderTextElement && title !== null) {
            placeholderTextElement.textContent = title;
        }
        if (placeholderHintElement && hint !== null) {
            placeholderHintElement.textContent = hint;
        }
    }

    function clearOverlay() {
        if (!overlayCanvas || !overlayCtx) return;
        overlayCtx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
    }

    function computeContainedRect(srcW, srcH, boxW, boxH) {
        if (!srcW || !srcH || !boxW || !boxH) {
            return { x: 0, y: 0, w: boxW, h: boxH };
        }

        const scale = Math.min(boxW / srcW, boxH / srcH);
        const w = srcW * scale;
        const h = srcH * scale;

        return {
            x: (boxW - w) / 2,
            y: (boxH - h) / 2,
            w,
            h
        };
    }

    function drawLandmarks(landmarks) {
        if (!overlayCanvas || !overlayCtx || !viewportElement) return;

        const rect = viewportElement.getBoundingClientRect();
        const width = Math.max(1, Math.round(rect.width));
        const height = Math.max(1, Math.round(rect.height));

        if (overlayCanvas.width !== width || overlayCanvas.height !== height) {
            overlayCanvas.width = width;
            overlayCanvas.height = height;
        }

        overlayCtx.clearRect(0, 0, width, height);

        if (!Array.isArray(landmarks) || landmarks.length < 21) {
            return;
        }

        const srcW = videoElement && videoElement.videoWidth
            ? videoElement.videoWidth
            : width;

        const srcH = videoElement && videoElement.videoHeight
            ? videoElement.videoHeight
            : height;

        const box = computeContainedRect(srcW, srcH, width, height);

        const mapPoint = (point) => {
            const u = lastSentLayout
                ? (point[0] * lastSentLayout.targetW - lastSentLayout.offsetX) / lastSentLayout.drawW
                : point[0];
            const v = lastSentLayout
                ? (point[1] * lastSentLayout.targetH - lastSentLayout.offsetY) / lastSentLayout.drawH
                : point[1];
            return [
                box.x + u * box.w,
                box.y + v * box.h
            ];
        };

        overlayCtx.save();
        overlayCtx.lineWidth = 2.5;
        overlayCtx.strokeStyle = "rgba(101, 216, 232, 0.92)";
        overlayCtx.shadowColor = "rgba(101, 216, 232, 0.6)";
        overlayCtx.shadowBlur = 6;

        for (const [startIdx, endIdx] of HAND_CONNECTIONS) {
            const p1 = landmarks[startIdx];
            const p2 = landmarks[endIdx];

            if (!p1 || !p2) continue;

            const [x1, y1] = mapPoint(p1);
            const [x2, y2] = mapPoint(p2);

            overlayCtx.beginPath();
            overlayCtx.moveTo(x1, y1);
            overlayCtx.lineTo(x2, y2);
            overlayCtx.stroke();
        }

        overlayCtx.fillStyle = "#ffe07d";
        overlayCtx.shadowBlur = 4;

        for (const point of landmarks) {
            if (!point) continue;

            const [x, y] = mapPoint(point);

            overlayCtx.beginPath();
            overlayCtx.arc(
                x,
                y,
                3.2,
                0,
                Math.PI * 2
            );
            overlayCtx.fill();
        }

        overlayCtx.restore();
    }

    function mapCameraError(error) {
        const name = error && error.name ? error.name : "";

        if (
            !window.isSecureContext &&
            window.location.hostname !== "localhost" &&
            window.location.hostname !== "127.0.0.1"
        ) {
            return {
                label: "HTTPS REQUIRED",
                message: "Webcam access requires HTTPS (Vercel production) or localhost."
            };
        }

        if (name === "NotAllowedError" || name === "PermissionDeniedError") {
            return {
                label: "PERMISSION DENIED",
                message: "Camera permission denied. Allow webcam access in your browser settings and try again."
            };
        }

        if (name === "NotFoundError" || name === "DevicesNotFoundError") {
            return {
                label: "NO CAMERA FOUND",
                message: "No webcam detected. Connect a camera and try again."
            };
        }

        if (name === "NotReadableError" || name === "TrackStartError") {
            return {
                label: "CAMERA IN USE",
                message: "Camera is already in use by another app or tab."
            };
        }

        return {
            label: "CAMERA ERROR",
            message: "Unable to access your webcam. Please check browser permissions."
        };
    }

    function stopCaptureLoop() {
        if (captureTimer !== null) {
            window.clearInterval(captureTimer);
            captureTimer = null;
        }

        frameInFlight = false;
        frameSentAt = 0;
    }

    function releaseMediaStream() {
        stopCaptureLoop();

        if (mediaStream) {
            mediaStream.getTracks().forEach(track => {
                try {
                    track.stop();
                } catch {
                    // Ignore track teardown errors.
                }
            });

            mediaStream = null;
        }

        if (videoElement) {
            try {
                videoElement.pause();
            } catch {
                // Ignore.
            }

            videoElement.srcObject = null;
        }

        if (viewportElement) {
            viewportElement.classList.remove("has-video");
        }

        browserCameraActive = false;
        lastSentLayout = null;
        clearOverlay();
    }

    function computeCaptureLayout(srcW, srcH, maxWidth) {
        // Fit source frame inside an exact 16:9 canvas (preserving square pixels via
        // letterboxing/pillarboxing when a webcam ignores the 16:9 getUserMedia hint)
        // so MediaPipe's normalized (x, y, z) coordinates match CameraManager (1280x720).
        const naturalTargetW = srcW >= srcH * TARGET_ASPECT
            ? srcW
            : Math.round(srcH * TARGET_ASPECT);
        const targetW = Math.max(16, Math.min(maxWidth, naturalTargetW));
        const targetH = Math.max(16, Math.round(targetW / TARGET_ASPECT));

        const scale = Math.min(targetW / srcW, targetH / srcH);
        const drawW = Math.max(1, Math.round(srcW * scale));
        const drawH = Math.max(1, Math.round(srcH * scale));
        const offsetX = Math.round((targetW - drawW) / 2);
        const offsetY = Math.round((targetH - drawH) / 2);

        return { targetW, targetH, drawW, drawH, offsetX, offsetY };
    }

    function captureAndSendFrame() {
        if (!streamActive || !browserCameraActive || localStreamMode) return;
        if (!videoElement || videoElement.readyState < 2 || !videoElement.videoWidth) return;
        if (!window.GameSocket || !window.GameSocket.connected) return;

        // Avoid building a backlog when backend latency spikes.
        // Recover after 1.5 seconds if an acknowledgement is dropped.
        const now = Date.now();

        if (frameInFlight && (now - frameSentAt < 1500)) {
            return;
        }

        const cfg = getConfig();
        const maxWidth = cfg.MAX_FRAME_WIDTH || 640;

        const srcW = videoElement.videoWidth;
        const srcH = videoElement.videoHeight;

        const layout = computeCaptureLayout(srcW, srcH, maxWidth);
        const { targetW, targetH, drawW, drawH, offsetX, offsetY } = layout;

        if (!cameraDiagnosticsLogged) {
            console.info("[PinkyCamera] Frame sent to backend:", {
                sourceWidth: srcW,
                sourceHeight: srcH,
                sentWidth: targetW,
                sentHeight: targetH,
                drawWidth: drawW,
                drawHeight: drawH,
                letterboxed: offsetX > 0 || offsetY > 0,
                maxFrameWidth: maxWidth,
                jpegQuality: cfg.JPEG_QUALITY || 0.85,
                mirrored: true
            });

            cameraDiagnosticsLogged = true;
        }

        if (!captureCanvas) {
            captureCanvas = document.createElement("canvas");
            captureCtx = captureCanvas.getContext("2d");
        }

        if (!captureCtx) return;

        if (
            captureCanvas.width !== targetW ||
            captureCanvas.height !== targetH
        ) {
            captureCanvas.width = targetW;
            captureCanvas.height = targetH;
        }

        captureCtx.fillStyle = "#000000";
        captureCtx.fillRect(0, 0, targetW, targetH);

        // Mirror horizontally to match CameraManager's cv2.flip(frame, 1).
        captureCtx.save();
        captureCtx.translate(targetW, 0);
        captureCtx.scale(-1, 1);
        captureCtx.drawImage(
            videoElement,
            offsetX,
            offsetY,
            drawW,
            drawH
        );
        captureCtx.restore();

        let dataUrl;

        try {
            dataUrl = captureCanvas.toDataURL(
                "image/jpeg",
                cfg.JPEG_QUALITY || 0.85
            );
        } catch {
            return;
        }

        const commaIdx = dataUrl.indexOf(",");
        const base64 = commaIdx >= 0
            ? dataUrl.slice(commaIdx + 1)
            : dataUrl;

        if (!base64) return;

        const sendFn = calibrationMode
            ? window.GameSocket.sendCalibrationFrame
            : window.GameSocket.sendFrame;
        if (typeof sendFn !== "function") return;

        const sent = sendFn({
            image: base64,
            mime_type: "image/jpeg",
            timestamp: now
        });

        if (sent) {
            lastSentLayout = layout;
            frameInFlight = true;
            frameSentAt = now;
        }
    }

    function startCaptureLoop() {
        stopCaptureLoop();

        const cfg = getConfig();
        const rawFps = calibrationMode
            ? (cfg.CALIBRATION_FPS || 20)
            : (cfg.CAMERA_FPS || 8);
        const fps = Math.max(
            2,
            Math.min(calibrationMode ? 30 : 12, rawFps)
        );

        const intervalMs = Math.round(1000 / fps);

        captureTimer = window.setInterval(
            captureAndSendFrame,
            intervalMs
        );
    }

    function applyTargets(targets) {
        if (!targets) return;
        videoElement = targets.videoElement || null;
        overlayCanvas = targets.overlayCanvas || null;
        overlayCtx = overlayCanvas ? overlayCanvas.getContext("2d") : null;
        viewportElement = targets.viewportElement || null;
        statusElement = targets.statusElement || null;
        placeholderTextElement = targets.placeholderTextElement || null;
        placeholderHintElement = targets.placeholderHintElement || null;
    }

    function drawCalibrationGuide(state) {
        if (!overlayCanvas || !overlayCtx || !viewportElement) return;

        const rect = viewportElement.getBoundingClientRect();
        const width = Math.max(1, Math.round(rect.width));
        const height = Math.max(1, Math.round(rect.height));

        if (overlayCanvas.width !== width || overlayCanvas.height !== height) {
            overlayCanvas.width = width;
            overlayCanvas.height = height;
        }

        const guideStatus = state && state.guide_status ? state.guide_status : "idle";
        const colorMap = {
            ok: "#5ce3a1",
            warn: "#ffc44f",
            error: "#ff7272",
            idle: "#65d8e8"
        };
        const accent = colorMap[guideStatus] || "#65d8e8";

        // Draw hand skeleton first so guide box ticks stay crisp on top.
        drawLandmarks(state ? state.landmarks : null);

        const srcW = videoElement && videoElement.videoWidth
            ? videoElement.videoWidth
            : width;
        const srcH = videoElement && videoElement.videoHeight
            ? videoElement.videoHeight
            : height;
        const box = computeContainedRect(srcW, srcH, width, height);

        const guideX = box.x + box.w * 0.14;
        const guideY = box.y + box.h * 0.12;
        const guideW = box.w * 0.72;
        const guideH = box.h * 0.76;

        overlayCtx.save();

        // Subtle outer mask highlighting the target calibration zone.
        overlayCtx.fillStyle = "rgba(4, 15, 29, 0.28)";
        overlayCtx.beginPath();
        overlayCtx.rect(box.x, box.y, box.w, box.h);
        overlayCtx.rect(guideX, guideY, guideW, guideH);
        overlayCtx.fill("evenodd");

        // Dashed guide box.
        overlayCtx.strokeStyle = accent;
        overlayCtx.lineWidth = 2.5;
        overlayCtx.setLineDash([10, 8]);
        overlayCtx.strokeRect(guideX, guideY, guideW, guideH);
        overlayCtx.setLineDash([]);

        // Crisp corner brackets.
        const tick = Math.max(14, Math.round(Math.min(guideW, guideH) * 0.11));
        overlayCtx.lineWidth = 4;
        const corners = [
            [guideX, guideY, tick, tick],
            [guideX + guideW, guideY, -tick, tick],
            [guideX, guideY + guideH, tick, -tick],
            [guideX + guideW, guideY + guideH, -tick, -tick]
        ];
        for (const [cx, cy, dx, dy] of corners) {
            overlayCtx.beginPath();
            overlayCtx.moveTo(cx, cy + dy);
            overlayCtx.lineTo(cx, cy);
            overlayCtx.lineTo(cx + dx, cy);
            overlayCtx.stroke();
        }

        // Optional detected hand bounding box indicator.
        if (state && state.hand_box) {
            const hb = state.hand_box;
            const mapPt = (nx, ny) => {
                const u = lastSentLayout
                    ? (nx * lastSentLayout.targetW - lastSentLayout.offsetX) / lastSentLayout.drawW
                    : nx;
                const v = lastSentLayout
                    ? (ny * lastSentLayout.targetH - lastSentLayout.offsetY) / lastSentLayout.drawH
                    : ny;
                return [box.x + u * box.w, box.y + v * box.h];
            };
            const [hx1, hy1] = mapPt(hb.min_x, hb.min_y);
            const [hx2, hy2] = mapPt(hb.max_x, hb.max_y);
            overlayCtx.strokeStyle = accent;
            overlayCtx.globalAlpha = 0.55;
            overlayCtx.lineWidth = 2;
            overlayCtx.strokeRect(hx1, hy1, hx2 - hx1, hy2 - hy1);
            overlayCtx.globalAlpha = 1;
        }

        overlayCtx.restore();
    }

    async function startCalibrationCamera(targets) {
        releaseMediaStream();
        calibrationMode = true;
        localStreamMode = false;
        calTargets = targets;
        applyTargets(calTargets);

        const ok = await startCamera();
        calibrationMode = true;
        startCaptureLoop();
        drawCalibrationGuide(lastCalibrationGuideState);
        return ok;
    }

    function stopCalibrationCamera(label = "CAMERA STOPPED") {
        calibrationMode = false;
        lastCalibrationGuideState = null;
        streamActive = false;
        releaseMediaStream();
        setStatus(label, false);
        calTargets = null;
        if (gameplayTargets) {
            applyTargets(gameplayTargets);
        }
    }

    function notifyCalibrationState(state) {
        frameInFlight = false;
        lastCalibrationGuideState = state || null;
        if (!calibrationMode || !streamActive) return;
        lastFrameAt = Date.now();
        drawCalibrationGuide(state);

        // Pipeline next frame immediately if collecting/transitioning for crisp throughput.
        if (
            state &&
            (state.status === "collecting" || state.status === "transition")
        ) {
            window.setTimeout(captureAndSendFrame, 0);
        }
    }

    async function startCamera() {
        localStreamMode = false;

        if (
            !navigator.mediaDevices ||
            typeof navigator.mediaDevices.getUserMedia !== "function"
        ) {
            const info = mapCameraError(null);

            setStatus(info.label, false);
            setPlaceholder(info.label, info.message);
            playAudio("camera_error");

            throw new Error(info.message);
        }

        if (mediaStream && browserCameraActive) {
            streamActive = true;
            startCaptureLoop();
            setStatus("LIVE CAMERA", true);
            return true;
        }

        setStatus("REQUESTING CAMERA", false);

        setPlaceholder(
            "Allow camera access",
            "Click Allow in your browser prompt to start playing"
        );

        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    facingMode: "user",
                    width: { ideal: 1280 },
                    height: { ideal: 720 },
                    aspectRatio: { ideal: 16 / 9 }
                },
                audio: false
            });

            mediaStream = stream;

            if (videoElement) {
                videoElement.srcObject = stream;
                await videoElement.play().catch(() => {});
            }

            // Diagnostic only: record the actual camera settings used by the browser.
            const videoTrack = stream.getVideoTracks()[0];

            console.info("[PinkyCamera] Actual camera track settings:", {
                ...(videoTrack && videoTrack.getSettings
                    ? videoTrack.getSettings()
                    : {}),
                videoWidth: videoElement ? videoElement.videoWidth : null,
                videoHeight: videoElement ? videoElement.videoHeight : null
            });

            cameraDiagnosticsLogged = false;

            if (imageElement) {
                imageElement.removeAttribute("src");
            }

            if (viewportElement) {
                viewportElement.classList.remove("has-frame");
                viewportElement.classList.add("has-video");
            }

            browserCameraActive = true;
            streamActive = true;
            lastFrameAt = Date.now();

            setStatus("LIVE CAMERA", true);
            playAudio("camera_ready");

            wasLive = true;

            if (gestureMessageElement && !calibrationMode) {
                gestureMessageElement.textContent =
                    "Show hand gesture (1–10 for toss)";
            }

            startCaptureLoop();

            return true;

        } catch (error) {
            releaseMediaStream();

            const info = mapCameraError(error);

            setStatus(info.label, false);
            setPlaceholder(info.label, info.message);
            playAudio("camera_error");

            throw new Error(info.message);
        }
    }

    function useLocalStreamMode() {
        // Backend explicitly runs in local Python webcam mode (CAMERA_MODE=local).
        localStreamMode = true;

        releaseMediaStream();

        streamActive = true;

        setStatus("WAITING FOR CAMERA", false);

        setPlaceholder(
            "Waiting for local camera stream...",
            "Server is running in local webcam mode"
        );
    }

    // Handles backend gesture_state responses (remote browser-camera mode).
    function handleGestureState(message) {
        frameInFlight = false;

        if (!streamActive || localStreamMode || calibrationMode) return;

        const data = message && message.data
            ? message.data
            : {};

        lastFrameAt = Date.now();

        drawLandmarks(data.landmarks);

        if (data.awaiting_release) {
            setStatus("REMOVE HAND", true);

            if (gestureMessageElement) {
                gestureMessageElement.textContent =
                    "Remove hand before next delivery";
            }

            return;
        }

        if (!data.hand_present) {
            setStatus("LIVE CAMERA", true);

            if (gestureMessageElement) {
                gestureMessageElement.textContent =
                    data.phase === "TOSS"
                        ? "Show 1–10 for the toss"
                        : "Show hand gesture to play";
            }

            return;
        }

        const stable = Number(data.stable_frames || 0);
        const required = Number(data.required_frames || 3);
        const raw = data.raw_prediction;
        const hasRaw = raw !== null && raw !== undefined;
        const displayRaw = hasRaw && Number(raw) === 11 ? "Dot" : raw;

        setStatus(
            hasRaw
                ? `DETECTING ${displayRaw}`
                : "HAND DETECTED",
            true
        );

        if (gestureMessageElement) {
            if (hasRaw) {
                gestureMessageElement.textContent =
                    `Hold steady: ${displayRaw} (${stable}/${required})`;
            } else {
                gestureMessageElement.textContent =
                    "Hand detected — hold gesture clearly";
            }
        }
    }

    // Handles backend camera_frame messages (local Python webcam mode).
    function handleFrame(message) {
        if (!streamActive || browserCameraActive) return;

        const data = message && message.data
            ? message.data
            : {};

        if (!data.image || !imageElement) return;

        imageElement.src =
            `data:${data.mime_type || "image/jpeg"};base64,${data.image}`;

        lastFrameAt = Date.now();

        if (!wasLive) {
            wasLive = true;
            playAudio("camera_ready");
        }

        if (viewportElement) {
            viewportElement.classList.add("has-frame");
        }

        setStatus("LIVE CAMERA", true);

        if (
            gestureMessageElement &&
            (
                gestureMessageElement.textContent === "Waiting for camera" ||
                gestureMessageElement.textContent === "Camera initializing..."
            )
        ) {
            gestureMessageElement.textContent =
                "Show hand gesture to play";
        }
    }

    function clearFrame(label = "CAMERA STOPPED") {
        if (imageElement) {
            imageElement.removeAttribute("src");
        }

        if (viewportElement) {
            viewportElement.classList.remove("has-frame");
        }

        clearOverlay();

        setStatus(label, false);

        lastFrameAt = 0;
        wasLive = false;
    }

    function setActive(isActive, label = "WAITING FOR CAMERA") {
        streamActive = Boolean(isActive);

        if (!streamActive) {
            releaseMediaStream();
            localStreamMode = false;
            clearFrame(label || "CAMERA STOPPED");

        } else if (!browserCameraActive && !lastFrameAt) {
            setStatus(label, false);
        }
    }

    function resetForMatch() {
        streamActive = true;
        localStreamMode = false;

        if (!browserCameraActive) {
            clearFrame("STARTING CAMERA");
        } else {
            clearOverlay();
            setStatus("LIVE CAMERA", true);
        }
    }

    function stop(label = "CAMERA STOPPED") {
        streamActive = false;
        localStreamMode = false;

        if (calibrationMode) {
            calibrationMode = false;
            lastCalibrationGuideState = null;
            calTargets = null;
        }

        releaseMediaStream();
        clearFrame(label);

        if (gameplayTargets) {
            applyTargets(gameplayTargets);
        }

        setPlaceholder(
            "Allow camera access to play",
            "Webcam starts automatically when you begin a match"
        );
    }

    function init() {
        videoElement = document.getElementById("liveCameraVideo");
        overlayCanvas = document.getElementById("cameraOverlayCanvas");
        overlayCtx = overlayCanvas
            ? overlayCanvas.getContext("2d")
            : null;

        imageElement = document.getElementById("liveCameraImage");
        statusElement = document.getElementById("cameraFeedStatus");

        viewportElement =
            document.getElementById("cameraViewport") ||
            (imageElement
                ? imageElement.closest(".camera-viewport")
                : null);

        gestureMessageElement =
            document.getElementById("gestureMessage");

        const placeholder =
            document.getElementById("cameraPlaceholder");

        if (placeholder) {
            const spans = placeholder.querySelectorAll("span");

            placeholderTextElement =
                spans.length > 1 ? spans[1] : null;

            placeholderHintElement =
                placeholder.querySelector("small");
        }

        gameplayTargets = {
            videoElement,
            overlayCanvas,
            viewportElement,
            statusElement,
            placeholderTextElement,
            placeholderHintElement
        };

        if (!viewportElement) {
            console.warn("PinkyCamera: #cameraViewport was not found.");
            return;
        }

        if (window.GameSocket) {
            window.GameSocket.off("camera_frame", handleFrame);
            window.GameSocket.on("camera_frame", handleFrame);

            window.GameSocket.off("gesture_state", handleGestureState);
            window.GameSocket.on("gesture_state", handleGestureState);
        }

        if (statusTimer !== null) {
            window.clearInterval(statusTimer);
        }

        statusTimer = window.setInterval(() => {
            if (!streamActive || browserCameraActive || !statusElement) {
                return;
            }

            if (!lastFrameAt) {
                setStatus("WAITING FOR CAMERA", false);

            } else if (Date.now() - lastFrameAt > 2500) {
                setStatus("CAMERA PAUSED", false);
            }

        }, 1000);

        window.addEventListener(
            "beforeunload",
            releaseMediaStream
        );
    }

    function destroy() {
        if (window.GameSocket) {
            window.GameSocket.off("camera_frame", handleFrame);
            window.GameSocket.off("gesture_state", handleGestureState);
        }

        if (statusTimer !== null) {
            window.clearInterval(statusTimer);
            statusTimer = null;
        }

        window.removeEventListener(
            "beforeunload",
            releaseMediaStream
        );

        stop("CAMERA STOPPED");
    }

    return {
        init,
        destroy,
        startCamera,
        startCalibrationCamera,
        stopCalibrationCamera,
        notifyCalibrationState,
        drawCalibrationGuide,
        useLocalStreamMode,
        setActive,
        resetForMatch,
        stop,
        clearFrame,
        isBrowserCameraActive: () => browserCameraActive,
        isCalibrationMode: () => calibrationMode
    };
})();

document.addEventListener("DOMContentLoaded", () => {
    if (window.PinkyCamera) {
        window.PinkyCamera.init();
    }
});