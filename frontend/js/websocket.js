// ============================================
// PINKY HIT - WEBSOCKET CLIENT
// Supports local ws://localhost:8765 and production wss:// URLs
// configured via window.PinkyConfig (js/env.js + js/config.js).
// ============================================

window.GameSocket = (() => {

    let socket = null;

    const listeners = new Map();

    let reconnectAttempts = 0;
    const MAX_RECONNECT_ATTEMPTS = 8;
    const BASE_RECONNECT_DELAY = 1500;
    const MAX_RECONNECT_DELAY = 15000;
    const MAX_BUFFERED_BYTES = 262144; // 256 KB frame backpressure cap

    let reconnectTimer = null;
    let manuallyClosed = false;
    let activeUrl = null;

    function resolveUrl(explicitUrl) {
        if (explicitUrl && typeof explicitUrl === "string") {
            let url = explicitUrl.trim();
            if (window.location.protocol === "https:" && url.startsWith("ws://")) {
                url = "wss://" + url.slice("ws://".length);
            }
            return url;
        }
        if (window.PinkyConfig && typeof window.PinkyConfig.getWebSocketUrl === "function") {
            return window.PinkyConfig.getWebSocketUrl();
        }
        return window.location.protocol === "https:" ? null : "ws://localhost:8765";
    }

    // ========================================
    // REGISTER EVENT LISTENER
    // ========================================

    function on(type, callback) {

        if (!listeners.has(type)) {
            listeners.set(type, []);
        }

        const callbacks = listeners.get(type);

        if (!callbacks.includes(callback)) {
            callbacks.push(callback);
        }

    }

    // ========================================
    // REMOVE EVENT LISTENER
    // ========================================

    function off(type, callback = null) {

        if (!listeners.has(type)) {
            return;
        }

        if (callback === null) {

            listeners.delete(type);

        } else {

            const callbacks = listeners.get(type);

            listeners.set(
                type,
                callbacks.filter(item => item !== callback)
            );

            if (listeners.get(type).length === 0) {
                listeners.delete(type);
            }

        }

    }

    // ========================================
    // EMIT MESSAGE
    // ========================================

    function emit(type, payload = {}) {

        if (
            !socket ||
            socket.readyState !== WebSocket.OPEN
        ) {
            console.error("WebSocket is not connected.");
            return false;
        }

        const message = {
            type: type,
            payload: payload
        };

        socket.send(JSON.stringify(message));

        if (type !== "camera_frame" && type !== "calibration_frame" && type !== "ping") {
            console.log("Sent to backend:", message);
        }

        return true;

    }

    // ========================================
    // SEND CAMERA FRAME (WITH BACKPRESSURE CHECK)
    // ========================================

    function sendFrame(payload) {

        if (
            !socket ||
            socket.readyState !== WebSocket.OPEN
        ) {
            return false;
        }

        if (socket.bufferedAmount > MAX_BUFFERED_BYTES) {
            return false;
        }

        try {
            socket.send(
                JSON.stringify({
                    type: "camera_frame",
                    payload: payload
                })
            );
            return true;
        } catch (error) {
            console.error("Failed to send camera frame:", error);
            return false;
        }

    }

    function sendCalibrationFrame(payload) {

        if (
            !socket ||
            socket.readyState !== WebSocket.OPEN
        ) {
            return false;
        }

        if (socket.bufferedAmount > MAX_BUFFERED_BYTES) {
            return false;
        }

        try {
            socket.send(
                JSON.stringify({
                    type: "calibration_frame",
                    payload: payload
                })
            );
            return true;
        } catch (error) {
            console.error("Failed to send calibration frame:", error);
            return false;
        }

    }

    // ========================================
    // DISPATCH EVENT
    // ========================================

    function dispatch(type, message) {

        const callbacks = listeners.get(type) || [];

        callbacks.forEach(callback => {

            try {
                callback(message);
            } catch (error) {
                console.error("Event callback error:", error);
            }

        });

        document.dispatchEvent(
            new CustomEvent("backend-message", {
                detail: message
            })
        );

    }

    // ========================================
    // CONNECTION STATUS
    // ========================================

    function onStatus(connected, reason = null) {

        document.dispatchEvent(
            new CustomEvent("backend-status", {
                detail: {
                    connected: connected,
                    configured: Boolean(resolveUrl()),
                    reason: reason
                }
            })
        );

    }

    // ========================================
    // CONNECT TO PYTHON SERVER
    // ========================================

    function connect(url) {

        const targetUrl = resolveUrl(url);
        activeUrl = targetUrl;

        if (!targetUrl) {
            onStatus(false, "BACKEND_URL_NOT_CONFIGURED");
            return Promise.reject(
                new Error(
                    "Backend WebSocket URL is not configured. Set BACKEND_WS_URL in Vercel environment variables."
                )
            );
        }

        manuallyClosed = false;

        return new Promise((resolve, reject) => {

            if (socket && socket.readyState === WebSocket.OPEN) {
                resolve();
                return;
            }

            if (socket && socket.readyState === WebSocket.CONNECTING) {
                reject(new Error("Connection already in progress."));
                return;
            }

            clearTimeout(reconnectTimer);

            let settled = false;

            try {

                socket = new WebSocket(targetUrl);

                const connection = socket;

                const timeout = setTimeout(() => {

                    if (connection.readyState === WebSocket.CONNECTING) {
                        connection.close();
                        if (!settled) {
                            settled = true;
                            reject(new Error("WebSocket connection timed out."));
                        }
                    }

                }, 15000);

                connection.onopen = () => {

                    clearTimeout(timeout);
                    reconnectAttempts = 0;

                    console.log("Connected to Pinky Hit backend!");
                    onStatus(true);

                    if (!settled) {
                        settled = true;
                        resolve();
                    }

                };

                connection.onmessage = (event) => {

                    let message;

                    try {
                        message = JSON.parse(event.data);
                    } catch (error) {
                        console.error("Invalid server response:", error);
                        return;
                    }

                    if (
                        message &&
                        message.type !== "camera_frame" &&
                        message.type !== "calibration_frame" &&
                        message.type !== "calibration_state" &&
                        message.type !== "gesture_state" &&
                        message.type !== "pong"
                    ) {
                        console.log("Received from backend:", message);
                    }

                    if (message && typeof message.type === "string") {
                        dispatch(message.type, message);
                    }

                };

                connection.onerror = (error) => {

                    console.error("WebSocket connection error:", error);
                    onStatus(false, "CONNECTION_ERROR");

                    if (!settled) {
                        settled = true;
                        reject(error);
                    }

                };

                connection.onclose = () => {

                    clearTimeout(timeout);
                    console.log("Disconnected from Pinky Hit backend.");
                    onStatus(false, "CLOSED");

                    if (socket === connection) {
                        socket = null;
                    }

                    if (!settled) {
                        settled = true;
                        reject(new Error("WebSocket connection closed."));
                    }

                    if (!manuallyClosed) {
                        scheduleReconnect(targetUrl);
                    }

                };

            } catch (error) {

                if (!settled) {
                    settled = true;
                    reject(error);
                }

            }

        });

    }

    // ========================================
    // AUTOMATIC RECONNECTION (EXPONENTIAL BACKOFF)
    // ========================================

    function scheduleReconnect(url) {

        if (
            manuallyClosed ||
            reconnectAttempts >= MAX_RECONNECT_ATTEMPTS
        ) {
            console.error("Maximum reconnection attempts reached.");
            return;
        }

        const attempt = reconnectAttempts;
        reconnectAttempts++;

        const delay = Math.min(
            MAX_RECONNECT_DELAY,
            BASE_RECONNECT_DELAY * Math.pow(1.6, attempt)
        ) + Math.floor(Math.random() * 400);

        console.log(`Reconnecting... Attempt ${reconnectAttempts} in ${delay}ms`);

        reconnectTimer = setTimeout(() => {

            connect(url).catch(error => {
                console.error("Reconnection failed:", error);
            });

        }, delay);

    }

    // ========================================
    // DISCONNECT
    // ========================================

    function close() {

        manuallyClosed = true;
        clearTimeout(reconnectTimer);
        reconnectTimer = null;

        if (socket) {
            const currentSocket = socket;
            socket = null;
            currentSocket.close();
        }

        onStatus(false, "CLOSED");

    }

    // ========================================
    // PUBLIC API
    // ========================================

    return {

        connect,
        emit,
        sendFrame,
        sendCalibrationFrame,
        on,
        off,
        close,
        getUrl: () => activeUrl || resolveUrl(),
        isConfigured: () => Boolean(resolveUrl()),

        get connected() {
            return (
                socket !== null &&
                socket.readyState === WebSocket.OPEN
            );
        }

    };

})();
