// ============================================
// PINKY HIT - CAMERA MANAGER
// Primary mode (public deployment): Browser webcam via getUserMedia().
//   Captures mirrored JPEG frames and streams them over WebSocket
//   to the Python backend's existing MediaPipe + KNN pipeline.
// Fallback mode (local CAMERA_MODE=local): Renders backend `camera_frame` JPEG stream.
// ============================================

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
    let frameInFlight = false;
    let frameSentAt = 0;
    let lastFrameAt = 0;
    let wasLive = false;

    const getConfig = () => window.PinkyConfig || {
        CAMERA_FPS: 8,
        JPEG_QUALITY: 0.7,
        MAX_FRAME_WIDTH: 480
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

        const srcW = videoElement && videoElement.videoWidth ? videoElement.videoWidth : width;
        const srcH = videoElement && videoElement.videoHeight ? videoElement.videoHeight : height;
        const box = computeContainedRect(srcW, srcH, width, height);

        overlayCtx.save();
        overlayCtx.lineWidth = 2.5;
        overlayCtx.strokeStyle = "rgba(101, 216, 232, 0.92)";
        overlayCtx.shadowColor = "rgba(101, 216, 232, 0.6)";
        overlayCtx.shadowBlur = 6;

        for (const [startIdx, endIdx] of HAND_CONNECTIONS) {
            const p1 = landmarks[startIdx];
            const p2 = landmarks[endIdx];
            if (!p1 || !p2) continue;
            overlayCtx.beginPath();
            overlayCtx.moveTo(box.x + p1[0] * box.w, box.y + p1[1] * box.h);
            overlayCtx.lineTo(box.x + p2[0] * box.w, box.y + p2[1] * box.h);
            overlayCtx.stroke();
        }

        overlayCtx.fillStyle = "#ffe07d";
        overlayCtx.shadowBlur = 4;
        for (const point of landmarks) {
            if (!point) continue;
            overlayCtx.beginPath();
            overlayCtx.arc(box.x + point[0] * box.w, box.y + point[1] * box.h, 3.2, 0, Math.PI * 2);
            overlayCtx.fill();
        }
        overlayCtx.restore();
    }

    function mapCameraError(error) {
        const name = error && error.name ? error.name : "";
        if (!window.isSecureContext && window.location.hostname !== "localhost" && window.location.hostname !== "127.0.0.1") {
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
        clearOverlay();
    }

    function captureAndSendFrame() {
        if (!streamActive || !browserCameraActive || localStreamMode) return;
        if (!videoElement || videoElement.readyState < 2 || !videoElement.videoWidth) return;
        if (!window.GameSocket || !window.GameSocket.connected) return;

        // Avoid building a backlog when backend latency spikes; recover after 1.5s if ack dropped.
        const now = Date.now();
        if (frameInFlight && (now - frameSentAt < 1500)) {
            return;
        }

        const cfg = getConfig();
        const maxWidth = cfg.MAX_FRAME_WIDTH || 480;
        const srcW = videoElement.videoWidth;
        const srcH = videoElement.videoHeight;
        const targetW = Math.min(maxWidth, srcW);
        const targetH = Math.max(16, Math.round(srcH * (targetW / srcW)));

        if (!captureCanvas) {
            captureCanvas = document.createElement("canvas");
            captureCtx = captureCanvas.getContext("2d");
        }
        if (!captureCtx) return;

        if (captureCanvas.width !== targetW || captureCanvas.height !== targetH) {
            captureCanvas.width = targetW;
            captureCanvas.height = targetH;
        }

        // Mirror horizontally so frames match CameraManager's cv2.flip(frame, 1) training format.
        captureCtx.save();
        captureCtx.translate(targetW, 0);
        captureCtx.scale(-1, 1);
        captureCtx.drawImage(videoElement, 0, 0, targetW, targetH);
        captureCtx.restore();

        let dataUrl;
        try {
            dataUrl = captureCanvas.toDataURL("image/jpeg", cfg.JPEG_QUALITY || 0.7);
        } catch {
            return;
        }

        const commaIdx = dataUrl.indexOf(",");
        const base64 = commaIdx >= 0 ? dataUrl.slice(commaIdx + 1) : dataUrl;
        if (!base64) return;

        const sent = window.GameSocket.sendFrame({
            image: base64,
            mime_type: "image/jpeg",
            timestamp: now
        });

        if (sent) {
            frameInFlight = true;
            frameSentAt = now;
        }
    }

    function startCaptureLoop() {
        stopCaptureLoop();
        const cfg = getConfig();
        const fps = Math.max(2, Math.min(12, cfg.CAMERA_FPS || 8));
        const intervalMs = Math.round(1000 / fps);
        captureTimer = window.setInterval(captureAndSendFrame, intervalMs);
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
        setPlaceholder("Allow camera access", "Click Allow in your browser prompt to start playing");

        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    facingMode: "user",
                    width: { ideal: 640 },
                    height: { ideal: 480 }
                },
                audio: false
            });

            mediaStream = stream;
            if (videoElement) {
                videoElement.srcObject = stream;
                await videoElement.play().catch(() => {});
            }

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

            if (gestureMessageElement) {
                gestureMessageElement.textContent = "Show hand gesture (1–10 for toss)";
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
        setPlaceholder("Waiting for local camera stream...", "Server is running in local webcam mode");
    }

    // Handles backend gesture_state responses (remote browser-camera mode).
    function handleGestureState(message) {
        frameInFlight = false;
        if (!streamActive || localStreamMode) return;

        const data = message && message.data ? message.data : {};
        lastFrameAt = Date.now();

        drawLandmarks(data.landmarks);

        if (data.awaiting_release) {
            setStatus("REMOVE HAND", true);
            if (gestureMessageElement) {
                gestureMessageElement.textContent = "Remove hand before next delivery";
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
        const required = Number(data.required_frames || 10);
        const raw = data.raw_prediction;

        setStatus(
            raw !== null && raw !== undefined ? `DETECTING ${raw}` : "HAND DETECTED",
            true
        );

        if (gestureMessageElement) {
            if (raw !== null && raw !== undefined) {
                gestureMessageElement.textContent = `Hold steady: ${raw} (${stable}/${required})`;
            } else {
                gestureMessageElement.textContent = "Hand detected — hold gesture clearly";
            }
        }
    }

    // Handles backend camera_frame messages (only emitted in local Python webcam mode).
    function handleFrame(message) {
        if (!streamActive || browserCameraActive) return;
        const data = message && message.data ? message.data : {};
        if (!data.image || !imageElement) return;

        imageElement.src = `data:${data.mime_type || "image/jpeg"};base64,${data.image}`;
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
            gestureMessageElement.textContent = "Show hand gesture to play";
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
        releaseMediaStream();
        clearFrame(label);
        setPlaceholder(
            "Allow camera access to play",
            "Webcam starts automatically when you begin a match"
        );
    }

    function init() {
        videoElement = document.getElementById("liveCameraVideo");
        overlayCanvas = document.getElementById("cameraOverlayCanvas");
        overlayCtx = overlayCanvas ? overlayCanvas.getContext("2d") : null;
        imageElement = document.getElementById("liveCameraImage");
        statusElement = document.getElementById("cameraFeedStatus");
        viewportElement = document.getElementById("cameraViewport")
            || (imageElement ? imageElement.closest(".camera-viewport") : null);
        gestureMessageElement = document.getElementById("gestureMessage");
        const placeholder = document.getElementById("cameraPlaceholder");
        if (placeholder) {
            const spans = placeholder.querySelectorAll("span");
            placeholderTextElement = spans.length > 1 ? spans[1] : null;
            placeholderHintElement = placeholder.querySelector("small");
        }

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
            if (!streamActive || browserCameraActive || !statusElement) return;
            if (!lastFrameAt) {
                setStatus("WAITING FOR CAMERA", false);
            } else if (Date.now() - lastFrameAt > 2500) {
                setStatus("CAMERA PAUSED", false);
            }
        }, 1000);

        window.addEventListener("beforeunload", releaseMediaStream);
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
        window.removeEventListener("beforeunload", releaseMediaStream);
        stop("CAMERA STOPPED");
    }

    return {
        init,
        destroy,
        startCamera,
        useLocalStreamMode,
        setActive,
        resetForMatch,
        stop,
        clearFrame,
        isBrowserCameraActive: () => browserCameraActive
    };
})();

document.addEventListener("DOMContentLoaded", () => {
    if (window.PinkyCamera) window.PinkyCamera.init();
});
