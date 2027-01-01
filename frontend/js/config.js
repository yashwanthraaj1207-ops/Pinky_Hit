// ============================================
// PINKY HIT - RUNTIME ENVIRONMENT CONFIGURATION
// Local dev defaults to ws://localhost:8765.
// Production reads BACKEND_WS_URL injected into js/env.js
// (via scripts/build-env.js on Vercel) or <meta name="pinky-ws-url">.
// ============================================

window.PinkyConfig = (() => {
    const LOCAL_WS_DEFAULT = "ws://localhost:8765";

    function isLocalHost() {
        const { protocol, hostname } = window.location;
        if (protocol === "file:") return true;
        return (
            hostname === "localhost" ||
            hostname === "127.0.0.1" ||
            hostname === "[::1]" ||
            hostname === "::1"
        );
    }

    function normalizeToWebSocketUrl(rawUrl) {
        if (!rawUrl || typeof rawUrl !== "string") return null;
        const trimmed = rawUrl.trim().replace(/\/+$/, "");
        if (!trimmed) return null;

        let parsed;
        try {
            parsed = new URL(trimmed);
        } catch {
            return null;
        }

        if (parsed.protocol === "http:") {
            parsed.protocol = "ws:";
        } else if (parsed.protocol === "https:") {
            parsed.protocol = "wss:";
        } else if (parsed.protocol !== "ws:" && parsed.protocol !== "wss:") {
            return null;
        }

        // Prevent mixed-content WebSocket blocks when hosted over HTTPS.
        if (window.location.protocol === "https:" && parsed.protocol === "ws:") {
            parsed.protocol = "wss:";
        }

        return parsed.toString().replace(/\/+$/, "");
    }

    function getConfiguredRawUrl() {
        const envObj = window.PINKY_ENV && typeof window.PINKY_ENV === "object"
            ? window.PINKY_ENV
            : {};
        if (envObj.WS_URL && String(envObj.WS_URL).trim()) {
            return String(envObj.WS_URL).trim();
        }
        const meta = document.querySelector('meta[name="pinky-ws-url"]');
        if (meta && meta.content && meta.content.trim()) {
            return meta.content.trim();
        }
        return "";
    }

    function getWebSocketUrl() {
        const configured = normalizeToWebSocketUrl(getConfiguredRawUrl());
        if (configured) return configured;
        if (isLocalHost()) return LOCAL_WS_DEFAULT;
        return null;
    }

    function getHealthUrl() {
        const wsUrl = getWebSocketUrl();
        if (!wsUrl) return null;
        try {
            const parsed = new URL(wsUrl);
            parsed.protocol = parsed.protocol === "wss:" ? "https:" : "http:";
            parsed.pathname = "/health";
            parsed.search = "";
            parsed.hash = "";
            return parsed.toString();
        } catch {
            return null;
        }
    }

    return Object.freeze({
        getWebSocketUrl,
        getHealthUrl,
        isLocalHost,
        isConfigured: () => Boolean(getWebSocketUrl()),
        CAMERA_FPS: 8,
        CALIBRATION_FPS: 20,
        JPEG_QUALITY: 0.85,
        MAX_FRAME_WIDTH: 640
    });
})();
