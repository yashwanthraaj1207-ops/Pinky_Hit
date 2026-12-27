# Pinky Hit — Hand Cricket AI

An AI-powered Hand Cricket game where a human player competes against **Mr. Bull** (an intelligent computer opponent) as **Ms. Pinky**, using real-time hand gesture recognition (runs 1–11) via webcam, Computer Vision, Machine Learning, and WebSockets.

---

## Features

- Real-time browser webcam capture via `getUserMedia()` with mirrored live preview and 21-point hand skeleton overlay.
- Recognition of 11 hand gestures (1–10 plus Dot gesture 11).
- MediaPipe hand landmark extraction + 68-feature vector (normalized 21×3 coordinates + 5 wrist-to-fingertip distances).
- Trained KNN gesture classifier (`knn_model.pkl`, `scaler.pkl`, `imputer.pkl`, `iqr_config.pkl`).
- 10-frame gesture stabilization and hand-release gating between deliveries.
- Easy, Medium, and Hard AI opponent strategies.
- Multi-user isolated WebSocket game sessions with health-check endpoint and origin validation.
- Full pixel-arcade winter stadium UI, animations, announcements, 63 audio assets, and persistent scoreboard history.

---

## Architecture

```text
Browser (Vercel HTTPS)                Python Backend (Render WSS)
──────────────────────                ───────────────────────────
index.html + CSS + JS                 communication/main.py
getUserMedia() -> <canvas> JPEG  ───► decode_camera_frame()
                                      VisionPipeline.process_image()
                                        ├─ ImageProcessor
                                        ├─ HandDetector (MediaPipe)
                                        ├─ LandmarkExtractor
                                        ├─ FeatureExtractor (68 features)
                                        ├─ GesturePredictor (shared KNN)
                                        └─ GestureStabilizer (10 frames)
Hand overlay + Game UI           ◄─── gesture_state / TOSS / BALL / MATCH
```

- **Local webcam mode** (`CAMERA_MODE=local`) remains available for local developer testing.
- **Public deployment mode** (`CAMERA_MODE=remote`, default) never calls `cv2.VideoCapture(0)`.

---

## Project Structure

```text
Pinky_Hit/
├── backend/
│   ├── ai_engine/
│   │   ├── camera/               # Optional local OpenCV webcam manager
│   │   ├── machine_learning/     # GesturePredictor, preprocessing, training, evaluation
│   │   ├── models/               # Tracked trained artifacts (knn_model, scaler, imputer, iqr_config)
│   │   └── vision/               # MediaPipe detection, landmarks, features, stabilizer, pipeline
│   ├── ai_opponent/              # AI player, difficulty manager, strategy engine
│   ├── communication/            # Entry point, WebSocket server, session manager, bridge, controller
│   ├── game_logic/               # Rules, innings, match, and score managers
│   ├── .env.example              # Backend environment variable reference
│   └── requirements.txt          # Pinned Python 3.10 dependencies
├── frontend/
│   ├── assets/                   # Backgrounds, sprites, animations, icons, audio
│   ├── css/                      # Styles, animations, transitions, announcements
│   ├── js/                       # env.js, config.js, websocket.js, camera.js, game.js, main.js, etc.
│   ├── scripts/
│   │   └── build-env.js          # Injects BACKEND_WS_URL into js/env.js at Vercel build time
│   ├── index.html                # Static entry point
│   └── vercel.json               # Vercel static config, permissions & security headers
├── dataset/
│   └── raw/                      # Local training CSV (excluded from git)
├── tests/                        # Unit, integration, health-check & multi-session tests
├── render.yaml                   # Render Web Service Blueprint
├── DEPLOYMENT.md                 # Full Vercel + Render deployment instructions
├── .gitignore
└── README.md
```

---

## Tech Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript (`getUserMedia`, Canvas, WebSocket)
- **Backend:** Python 3.10, `websockets`
- **Computer Vision:** OpenCV, MediaPipe
- **Machine Learning:** NumPy, Pandas (training), Scikit-learn (KNN), Joblib
- **Hosting:** Vercel (Frontend), Render (Backend)

---

## Running Locally

### 1. Install backend dependencies

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

### 2. Start the backend

```powershell
cd backend
$env:CAMERA_MODE = "remote"
python -m communication.main
```

The server listens on `ws://0.0.0.0:8765` with health endpoint `http://localhost:8765/health`.

Set `$env:CAMERA_MODE = "local"` if you want Python itself to open your local webcam via OpenCV.

### 3. Serve the frontend

```powershell
cd frontend
python -m http.server 3000
```

Open `http://localhost:3000` in Chrome/Edge/Firefox and allow webcam access when starting a match.

---

## Running Tests

```powershell
$env:PYTHONPATH = "backend"
pytest tests -v
```

---

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for exact Vercel, Render, environment variable, CORS, and post-deployment verification steps.

- **Vercel:** Root Directory `frontend`, Framework Preset `Other`, Build Command `node scripts/build-env.js`, Output Directory `.`, env var `BACKEND_WS_URL`.
- **Render:** Root Directory `backend`, Start Command `python -m communication.main`, Health Check Path `/health`, env vars `ENVIRONMENT=production`, `HOST=0.0.0.0`, `CAMERA_MODE=remote`, `ALLOWED_ORIGINS`.
