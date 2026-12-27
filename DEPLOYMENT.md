# Pinky Hit — Production Deployment Guide

This guide deploys **Pinky Hit** publicly with:

- **Frontend (Static HTML/CSS/JS):** Vercel (`frontend/`)
- **Backend (Python WebSocket + MediaPipe + KNN):** Render (`backend/`)
- **Repository:** `https://github.com/yashwanthraaj1207-ops/Pinky_Hit.git` (branch: `main`)

---

## Architecture Overview

1. The player opens the Vercel HTTPS site.
2. When **Start Match** is clicked, the browser requests webcam access using `navigator.mediaDevices.getUserMedia()`.
3. The live `<video>` preview stays mirrored smoothly on the player's screen while `frontend/js/camera.js` captures mirrored JPEG frames (~8 FPS, max 480 px wide) onto an offscreen `<canvas>`.
4. Frames are sent over a secure WebSocket (`wss://`) to the Render backend (`camera_frame` message).
5. The Render backend validates and decodes each frame (`cv2.imdecode`), runs the existing `ImageProcessor` -> `HandDetector` (MediaPipe) -> `LandmarkExtractor` -> `FeatureExtractor` (68 features) -> `GesturePredictor` (shared KNN model) -> `GestureStabilizer` (10 stable frames), and returns:
   - `gesture_state` (21 normalized 2D hand landmarks for the live canvas overlay, detection progress, release cue)
   - `TOSS_COMPLETED`, `INVALID_TOSS_MOVE`, `BALL_COMPLETED`, `MATCH_COMPLETED` (with `scoreboard` and `status`)
6. Each WebSocket connection runs inside its own isolated `ClientSession`, so multiple players can play independently at the same time.
7. `cv2.VideoCapture(0)` is never called when `CAMERA_MODE=remote` (the production default).

---

## Prerequisites

- Code pushed to `main` on `https://github.com/yashwanthraaj1207-ops/Pinky_Hit.git`.
- These 4 trained model files must exist in Git under `backend/ai_engine/models/`:
  - `knn_model.pkl`
  - `scaler.pkl`
  - `imputer.pkl`
  - `iqr_config.pkl`
- GitHub, Render, and Vercel accounts connected to the repository.

---

## Step 1: Deploy Backend on Render

You can deploy via **Render Blueprint** (`render.yaml` at the repo root) or manually create a **Web Service** with the exact settings below.

| Setting | Value |
| --- | --- |
| **Service Type** | Web Service |
| **Runtime** | Python 3 |
| **Branch** | `main` |
| **Root Directory** | `backend` |
| **Build Command** | `pip install --upgrade pip && pip install -r requirements.txt && pip uninstall -y opencv-contrib-python opencv-python && pip install --no-deps --force-reinstall opencv-contrib-python-headless==4.11.0.86` |
| **Start Command** | `python -m communication.main` |
| **Health Check Path** | `/health` |

> **Why swap `opencv-contrib-python-headless`?**
> `mediapipe==0.10.21` declares `opencv-contrib-python` as a dependency, which expects desktop `libGL.so.1` libraries that are often missing in minimal Linux containers. Replacing it with `opencv-contrib-python-headless==4.11.0.86` avoids `ImportError: libGL.so.1` without changing MediaPipe or ML behavior.

### Render Environment Variables

| Variable | Value | Notes |
| --- | --- | --- |
| `PYTHON_VERSION` | `3.10.11` | Matches local training/test environment and `scikit-learn==1.7.2` / `mediapipe==0.10.21` |
| `ENVIRONMENT` | `production` | Enables strict origin checks and suppresses dev defaults |
| `HOST` | `0.0.0.0` | Required for Render container binding |
| `CAMERA_MODE` | `remote` | Required for public deployment (never calls `cv2.VideoCapture(0)`) |
| `ALLOWED_ORIGINS` | `https://<your-project>.vercel.app` | Comma-separated exact origins allowed for WebSocket & `/health` CORS (update after Step 2) |
| `MAX_SESSIONS` | `6` | Caps concurrent players to stay within instance RAM |
| `MAX_VISION_WORKERS` | `2` | Worker threads for frame inference |
| `MAX_FRAME_BYTES` | `524288` | Max decoded frame size (512 KB) |
| `MAX_FRAME_DIMENSION` | `1280` | Max frame width/height in pixels |

> **Note:** Render injects `PORT` automatically. Do not hardcode `PORT`.

### Verify Backend Health

Once deployed, open `https://<your-backend>.onrender.com/health` in a browser (use `GET`, as the `websockets` HTTP layer only handles `GET` requests). Expected JSON response:

```json
{
  "status": "ok",
  "service": "pinky-hit-backend",
  "environment": "production",
  "camera_mode": "remote",
  "model_loaded": true,
  "active_sessions": 0,
  "active_games": 0,
  "max_sessions": 6
}
```

Any other HTTP path (such as `/backend/ai_engine/models/knn_model.pkl` or `/dataset/raw/hand_gestures.csv`) returns `404 Not Found`.

---

## Step 2: Deploy Frontend on Vercel

Import `https://github.com/yashwanthraaj1207-ops/Pinky_Hit.git` in Vercel with the exact settings below:

| Setting | Value |
| --- | --- |
| **Root Directory** | `frontend` |
| **Framework Preset** | `Other` |
| **Build Command** | `node scripts/build-env.js` |
| **Output Directory** | `.` |
| **Production Branch** | `main` |

`frontend/vercel.json` is already configured with:

- `Permissions-Policy: camera=(self), microphone=(), geolocation=()` (allows webcam access on your domain).
- Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
- Fresh caching (`no-cache`) for `index.html`, `js/env.js`, and `js/config.js`, and 24h caching for `assets/*`.

### Vercel Environment Variables

| Variable | Value | Notes |
| --- | --- | --- |
| `BACKEND_WS_URL` | `wss://<your-backend>.onrender.com` | Public Render WebSocket URL (`https://` is automatically converted to `wss://` by `scripts/build-env.js`). Do **not** store secrets here. |

After deploying Vercel, copy your final production URL (for example `https://pinky-hit.vercel.app`) and set `ALLOWED_ORIGINS` on Render (Step 1), then redeploy/restart the Render service.

If you also want Vercel **Preview** deployments to connect, add the specific preview origin (or an explicit pattern such as `https://pinky-hit-*.vercel.app`) to `ALLOWED_ORIGINS` in Render.

---

## Step 3: Post-Deployment Checklist

1. Open the Vercel HTTPS URL and confirm `BACKEND CONNECTED` appears in Settings/Match footer (allow ~30–60s on Render Free tier cold start).
2. Click **PLAY** -> **START MATCH** and grant browser camera permission.
3. Confirm your mirrored live video appears and holding a hand in view displays the cyan landmark skeleton overlay and `Hold steady: <N> (x/10)`.
4. Play through Toss -> Batting/Bowling -> Match Complete -> Result Screen -> Scoreboard history.
5. Open a second browser tab/device and start a match simultaneously to confirm independent sessions.
6. Confirm browser DevTools Console has zero mixed-content errors, zero missing assets, and zero leaked secrets.

---

## Performance & Hosting Notes

- **Memory usage:** Loading the shared KNN model + one MediaPipe HandDetector instance measured ~254 MB RSS locally. Render Free tier provides 512 MB RAM; `MAX_SESSIONS=6` guards against runaway connections, and upgrading to a Render Starter instance (or higher) is recommended for multiple simultaneous active players.
- **Cold starts:** Render Free web services spin down after 15 minutes of inactivity. The frontend sends a non-blocking `GET /health` wake-up ping on page load and retries WebSocket connections with exponential backoff.
- **Health monitor tools:** Because `websockets==16.1.1` only accepts HTTP `GET` requests, configure any external uptime monitor to use `GET /health` (not `HEAD /health`).

---

## Local Development

### Remote/Browser Camera Mode (matches production)

```powershell
# Terminal 1 — Backend (from backend/)
cd backend
$env:CAMERA_MODE = "remote"
$env:ENVIRONMENT = "development"
python -m communication.main

# Terminal 2 — Frontend static server (from frontend/)
cd frontend
python -m http.server 3000
```

Open `http://localhost:3000` (localhost is treated as a secure context by browsers, so `getUserMedia()` works over HTTP locally).

### Legacy Local OpenCV Webcam Mode (optional dev testing)

```powershell
cd backend
$env:CAMERA_MODE = "local"
$env:ENVIRONMENT = "development"
python -m communication.main
```

The frontend automatically detects `"camera_mode": "local"` from `game_started` and renders backend-streamed JPEG frames.
