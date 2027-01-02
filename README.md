# 🏏 PINKY HIT — AI-POWERED HAND CRICKET

### Bringing the traditional game of hand cricket into the world of Artificial Intelligence.

**Computer Vision | Machine Learning | Python | MediaPipe | KNN | WebSockets | JavaScript**

<p align="center">
  <strong>Where Childhood Meets Artificial Intelligence.</strong>
</p>

---

## 🌟 About the Project

Remember playing hand cricket with friends during school breaks?

Showing fingers, predicting numbers, celebrating boundaries, and arguing over whether someone was OUT?

**Pinky Hit brings that nostalgic childhood experience into a digital world using Artificial Intelligence.**

Pinky Hit is an AI-powered hand cricket game where a human player competes against **Mr. Bull**, an intelligent computer opponent, as **Ms. Pinky**.

Instead of manually selecting numbers, players can show hand gestures in front of their webcam. The system captures the hand movements, extracts meaningful features, recognises the displayed cricket number using a trained Machine Learning model, and processes the game in real time.

The project combines Computer Vision, Machine Learning, an AI opponent, game logic, and real-time WebSocket communication to recreate traditional hand cricket as an interactive browser-based experience.

**Our goal:** Make a traditional childhood game smarter, more interactive, and accessible through a web browser.

---

## 🎯 Project Objectives

- Transform traditional hand cricket into an AI-powered digital experience.
- Recognise hand gestures using Computer Vision.
- Extract meaningful features from hand landmarks.
- Train a Machine Learning model to classify hand gestures.
- Develop an intelligent computer-controlled cricket opponent.
- Implement real-time communication between frontend and backend.
- Create an engaging gaming experience with animations, sound effects, and interactive elements.
- Deploy the application publicly through modern cloud hosting platforms.

---

## ✨ Key Features

### 🖐️ AI Hand Gesture Recognition
- Real-time browser webcam capture using `getUserMedia()`.
- Mirrored live camera preview.
- 21-point hand landmark detection and skeleton overlay.
- Recognition of 11 hand gestures: numbers 1–10 and Dot gesture 11.
- Browser-based image capture with backend-side gesture processing.

### 🧠 Machine Learning
- K-Nearest Neighbors (KNN) gesture classification.
- MediaPipe hand landmark extraction.
- 68-dimensional feature vector:
  - 21 × 3 normalized landmark coordinates.
  - 5 wrist-to-fingertip distance features.
- Data preprocessing, scaling, and imputation.
- Trained model artifacts:
  - `knn_model.pkl`
  - `scaler.pkl`
  - `imputer.pkl`
  - `iqr_config.pkl`
- Per-player personalized calibration:
  - Isolated datasets (`dataset/players/<player_id>/hand_gestures.csv`) and models (`backend/ai_engine/models/players/<player_id>/`).
  - Automatic 11-gesture collection (`1,000` samples per gesture in fresh mode, plus optional append mode).
  - Automated validation, train/test split, cross-validation, and best-k selection across distance-weighted Euclidean KNN (`k=3, 5, 7`), saving `model.pkl`, `scaler.pkl`, `imputer.pkl`, `iqr_config.pkl`, and `metadata.json`.
  - Saved datasets are preserved after training (only replaced when running `fresh` calibration again for the same player ID).

### 🎯 Gesture Stabilisation
- 3-frame gesture stabilisation (confidence threshold `0.75`).
- Hand-release gating between deliveries.
- More consistent gesture predictions during gameplay.

### 🤖 Intelligent AI Opponent
- Computer-controlled opponent: Mr. Bull.
- Easy, Medium, and Hard difficulty levels.
- Strategy-based gameplay decisions.

### 🏏 Cricket Game Engine
- Toss mechanism.
- Batting and bowling innings.
- Run calculation.
- Wicket detection.
- Scoreboard management.
- Match result calculation.

### 🎮 Interactive Gaming Experience
- Custom pixel-arcade winter stadium interface.
- Ms. Pinky and opponent characters.
- Ball, scoring, and character animations.
- Game announcements and transitions.
- 63 audio assets, including sound effects and background music.
- Persistent scoreboard history.

### 🔌 Real-Time Communication
- WebSocket-based frontend/backend communication.
- Secure WebSocket connections (`WSS`) in production.
- Live gesture predictions and game updates.
- Isolated game sessions for multiple users.
- Backend health-check endpoint.
- Browser-origin validation.

---

## 🏗️ System Architecture

Pinky Hit follows a modular architecture that separates the browser interface, AI processing, game management, and communication.

### High-Level Architecture

```text
                  PLAYER
                    |
                    v
             FRONTEND (BROWSER)
           HTML + CSS + JavaScript
                    |
                    v
              Browser Camera
               getUserMedia()
                    |
                    v
             Canvas Frame Capture
                    |
                    v
           SECURE WEBSOCKET (WSS)
                    |
                    v
             PYTHON BACKEND
                    |
          +---------+---------+
          |         |         |
          v         v         v
       AI ENGINE GAME LOGIC AI OPPONENT
          |         |         |
          v         v         v
      GESTURE     SCORE     STRATEGY
    RECOGNITION  MANAGER    ENGINE
          |         |         |
          +---------+---------+
                    |
                    v
              GAME RESULTS
                    |
                    v
             WEBSOCKET RESPONSE
                    |
                    v
              FRONTEND UI
```

### Detailed AI Processing Pipeline

```text
Browser Webcam
      |
      v
Canvas JPEG Capture
      |
      v
WebSocket Transmission
      |
      v
Python Backend
      |
      v
decode_camera_frame()
      |
      v
Vision Pipeline
      |
      +--> Image Processor
      |
      +--> Hand Detector (MediaPipe)
      |
      +--> Landmark Extractor
      |
      +--> Feature Extractor (68 features)
      |
      +--> Gesture Predictor (KNN)
      |
      +--> Gesture Stabilizer (3 frames)
      |
      v
Recognised Gesture
      |
      v
Cricket Game Logic
      |
      v
AI Opponent + Score Manager
      |
      v
WebSocket Game Update
      |
      v
Frontend Animation + Scoreboard
```

### Main Components

| Component | Responsibility |
|---|---|
| AI Engine | Hand detection and gesture recognition |
| Computer Vision | Landmark extraction and image processing |
| Machine Learning | Gesture classification using KNN |
| AI Opponent | Difficulty-based cricket decisions |
| Game Logic | Cricket rules, innings, and scoring |
| Communication | WebSocket connections and session management |
| Frontend | Interface, camera preview, and animations |

---

## 🛠️ Technology Stack

### Programming Languages
- Python 3.10
- JavaScript
- HTML5
- CSS3

### Artificial Intelligence & Computer Vision
- OpenCV
- MediaPipe
- NumPy

### Machine Learning & Data Processing
- Scikit-learn
- Pandas
- Joblib
- K-Nearest Neighbors (KNN)
- Feature extraction
- Feature scaling
- Missing-value imputation
- Model evaluation

### Backend
- Python
- WebSockets
- Asyncio

### Frontend
- HTML5
- CSS3
- Vanilla JavaScript
- Browser Camera API (`getUserMedia`)
- Canvas API
- WebSocket API

### Deployment & Version Control
- Git
- GitHub
- Vercel
- Render

---

## 📂 Project Structure

```text
Pinky_Hit/
│
├── backend/
│   ├── ai_engine/
│   │   ├── camera/
│   │   │   ├── camera_manager.py
│   │   │   └── camera_config.py
│   │   │
│   │   ├── machine_learning/
│   │   │   ├── adaptive_trainer.py
│   │   │   ├── calibration_manager.py
│   │   │   ├── dataset_collector.py
│   │   │   ├── gesture_predictor.py
│   │   │   ├── model_evaluator.py
│   │   │   ├── player_model_manager.py
│   │   │   ├── preprocessing.py
│   │   │   └── train_knn.py
│   │   │
│   │   ├── models/
│   │   │   ├── knn_model.pkl
│   │   │   ├── scaler.pkl
│   │   │   ├── imputer.pkl
│   │   │   ├── iqr_config.pkl
│   │   │   └── players/
│   │   │
│   │   └── vision/
│   │       ├── image_processor.py
│   │       ├── hand_detector.py
│   │       ├── landmark_extractor.py
│   │       ├── feature_extractor.py
│   │       ├── gesture_recognizer.py
│   │       ├── gesture_stabilizer.py
│   │       ├── vision_config.py
│   │       ├── vision_pipeline.py
│   │       └── visualizer.py
│   │
│   ├── ai_opponent/
│   │   ├── ai_player.py
│   │   ├── difficulty_manager.py
│   │   └── strategy_engine.py
│   │
│   ├── game_logic/
│   │   ├── game_logic.py
│   │   ├── innings_manager.py
│   │   ├── score_manager.py
│   │   └── match_manager.py
│   │
│   ├── communication/
│   │   ├── main.py
│   │   ├── server.py
│   │   ├── websocket_manager.py
│   │   ├── game_controller.py
│   │   └── vision_game_bridge.py
│   │
│   ├── .env.example
│   └── requirements.txt
│
├── frontend/
│   ├── assets/
│   │   ├── backgrounds/
│   │   ├── characters/
│   │   ├── effects/
│   │   ├── images/
│   │   ├── icons/
│   │   └── sound/
│   │
│   ├── css/
│   │   ├── animations.css
│   │   ├── announcements.css
│   │   ├── calibration.css
│   │   ├── game.css
│   │   ├── style.css
│   │   └── transitions.css
│   ├── js/
│   │   ├── animation_engine.js
│   │   ├── announcement_engine.js
│   │   ├── audio_manager.js
│   │   ├── calibration.js
│   │   ├── camera.js
│   │   ├── config.js
│   │   ├── env.js
│   │   ├── game.js
│   │   ├── main.js
│   │   ├── scoreboard.js
│   │   ├── snowfall.js
│   │   ├── transition_engine.js
│   │   └── websocket.js
│   │
│   ├── scripts/
│   │   └── build-env.js
│   │
│   ├── index.html
│   └── vercel.json
│
├── dataset/
│   ├── players/
│   └── raw/
│       └── hand_gestures.csv
│
├── tests/
│
├── pytest.ini
├── render.yaml
├── README.md
├── DEPLOYMENT.md
└── .gitignore
```

*Note: This is a high-level representation of the project structure. Some implementation-specific files and folders may vary with the repository version. Training datasets (`dataset/raw/*.csv`, `dataset/processed/*.csv`, `dataset/players/`) and per-player models (`backend/ai_engine/models/players/`) are kept out of the public Git repository; default trained model artifacts are included for inference.*

---

## ⚙️ How the AI Works

Pinky Hit processes the player's hand gestures through the following stages.

### 1. Image Acquisition
The browser requests webcam permission and captures the player's hand using `getUserMedia()`.

### 2. Frame Transmission
The frontend captures camera frames using Canvas, encodes them as JPEG images, and sends them to the Python backend through a WebSocket connection.

### 3. Image Processing
The backend decodes and validates the incoming image before passing it to the computer vision pipeline.

### 4. Hand Detection
MediaPipe identifies the player's hand and detects 21 hand landmarks.

### 5. Landmark Extraction
The system extracts the relevant landmark coordinates for further processing.

### 6. Feature Extraction
The landmark data is converted into a 68-dimensional numerical feature vector.

### 7. Data Preprocessing
The feature vector is processed using the trained preprocessing components, including imputation and scaling.

### 8. Gesture Classification
The trained KNN model predicts the player's displayed hand gesture.

### 9. Gesture Stabilisation
A stabilisation mechanism evaluates predictions across multiple frames and uses hand-release gating between deliveries to reduce inconsistent readings.

### 10. Game Processing
The recognised gesture is passed to the cricket game engine. The game logic evaluates runs, wickets, innings, and match conditions.

### 11. AI Opponent Decision
Mr. Bull uses the selected difficulty level and strategy logic to compete against the player.

### 12. Result Display
The backend sends game events and updates through WebSockets. The frontend displays the result through animations, announcements, audio, and the scoreboard.

---

## 💻 Running the Project Locally

### Prerequisites

Install the following:

- Python 3.10
- Git
- A modern web browser
- A working webcam

### Step 1: Clone the Repository

```bash
git clone https://github.com/yashwanthraaj1207-ops/Pinky_Hit.git

cd Pinky_Hit
```

### Step 2: Create a Virtual Environment

**Windows PowerShell**

```powershell
python -m venv venv

.\venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
python3 -m venv venv

source venv/bin/activate
```

### Step 3: Install Backend Dependencies

```bash
pip install -r backend/requirements.txt
```

### Step 4: Start the Python Backend

Open Terminal 1:

```powershell
cd backend

$env:CAMERA_MODE = "remote"

python -m communication.main
```

The backend listens on port `8765` by default.

WebSocket endpoint:

```text
ws://localhost:8765/
```

Health endpoint:

```text
http://localhost:8765/health
```

For local developer testing with a Python-managed webcam, use:

```powershell
$env:CAMERA_MODE = "local"

python -m communication.main
```

### Step 5: Start the Frontend

Open Terminal 2:

```bash
cd frontend

python -m http.server 5500
```

### Step 6: Open the Application

Visit:

```text
http://localhost:5500
```

Allow camera permission when prompted.

Make sure the frontend's WebSocket configuration points to the local backend:

```text
ws://localhost:8765
```

---

## 🧪 Testing

The project includes tests covering important application components.

Testing areas include:

- Camera processing
- Hand detection
- Landmark extraction
- Feature extraction
- KNN prediction
- Adaptive calibration and per-player model management
- Gesture stabilisation
- Game logic
- Innings management
- Score management
- Match management
- AI opponent
- Difficulty management
- WebSocket manager
- Backend server
- Deployment and multi-session behaviour

Run the test suite from the project root (`pytest.ini` configures `pythonpath = backend` and `testpaths = tests`, so `pytest -v` also works directly):

**Windows PowerShell**

```powershell
$env:PYTHONPATH = "backend"

pytest tests -v
```

---

## ☁️ Deployment Architecture

Pinky Hit uses a single GitHub repository with two independent cloud hosting services.

### 1. Source Code — GitHub

Repository:

https://github.com/yashwanthraaj1207-ops/Pinky_Hit

GitHub stores the frontend, backend, trained model artifacts, deployment configuration, and tests.

### 2. Frontend — Vercel

**Live Website:**  
https://pinkyhit-steel.vercel.app/

Vercel hosts the static frontend.

Responsibilities:
- Serving HTML, CSS, JavaScript, and assets.
- Browser webcam access.
- Camera frame capture.
- Establishing secure WebSocket connections to the backend.

Configuration:

| Setting | Value |
|---|---|
| Root Directory | `frontend` |
| Framework Preset | Other |
| Build Command | `node scripts/build-env.js` |
| Output Directory | `.` |
| Environment Variable | `BACKEND_WS_URL` |

Production environment variable:

```text
BACKEND_WS_URL=wss://pinky-hit-backend.onrender.com
```

### 3. Python Backend — Render

**Backend URL:**  
https://pinky-hit-backend.onrender.com

Render hosts the Python WebSocket server.

Responsibilities:
- AI and computer vision processing.
- MediaPipe hand detection.
- KNN gesture prediction.
- Game logic and AI opponent.
- WebSocket communication.
- Session management.
- Health monitoring.

Configuration:

| Setting | Value |
|---|---|
| Root Directory | `backend` |
| Language | Python |
| Python Version | `3.10.11` |
| Build Command | `pip install --upgrade pip && pip install -r requirements.txt && pip uninstall -y opencv-contrib-python opencv-python && pip install --no-deps --force-reinstall opencv-contrib-python-headless==4.11.0.86` |
| Start Command | `python -m communication.main` |
| Health Check Path | `/health` |

Important production environment variables:

```text
PYTHON_VERSION=3.10.11
ENVIRONMENT=production
HOST=0.0.0.0
CAMERA_MODE=remote
MAX_SESSIONS=6
MAX_VISION_WORKERS=2
MAX_FRAME_BYTES=524288
MAX_FRAME_DIMENSION=1280
ALLOWED_ORIGINS=https://pinkyhit-steel.vercel.app
```

Render supplies the `PORT` environment variable automatically.

### 4. Frontend–Backend Communication

The production application uses secure WebSockets.

```text
Vercel Frontend (HTTPS)
        |
        | Browser webcam capture
        |
        v
Canvas JPEG Frames
        |
        | WSS
        v
Render Python Backend
        |
        | MediaPipe + KNN
        |
        v
Gesture Prediction
        |
        v
Game Logic + AI Opponent
        |
        | WSS
        v
Vercel Frontend
        |
        v
Game UI + Scoreboard
```

**Why WebSockets?**

Unlike traditional HTTP request-response communication, WebSockets maintain a persistent, two-way connection. This allows the browser to send camera frames and the backend to return gesture predictions and game updates continuously.

### 5. Deployment Modes

| Mode | Purpose |
|---|---|
| `CAMERA_MODE=local` | Local development using the Python-managed webcam |
| `CAMERA_MODE=remote` | Public deployment using the browser webcam |

In remote mode, the browser captures the webcam frames and sends them to the Python backend. The deployed server does not need to access a physical webcam using `cv2.VideoCapture(0)`.

### 6. Health Check

The backend exposes a health endpoint:

https://pinky-hit-backend.onrender.com/health

A successful response includes service status, environment, camera mode, model-loading status, active sessions, and session capacity.

---

## 🔮 Future Enhancements

- Real-time multiplayer hand cricket.
- Improved gesture recognition accuracy.
- Additional AI difficulty levels.
- Advanced AI opponent strategies.
- Player statistics and match history.
- Online leaderboards.
- Improved mobile responsiveness.
- Performance optimisation for real-time inference.
- Cloud-based model improvements.

---

## ❤️ The Story Behind Pinky Hit

Every great project begins with a simple idea.

Hand cricket was never just about numbers. It was about friendship, competition, quick decisions, and unforgettable childhood memories.

We wanted to bring that experience into a modern digital environment.

Instead of clicking buttons to select numbers, why not let players use their actual hands?

That question became the foundation of **Pinky Hit**.

Through Computer Vision, Machine Learning, and software engineering, we are turning a familiar childhood game into an interactive AI-powered experience.

**Built with curiosity, creativity, and a love for cricket.**

---

## 👨‍💻 Project Information

**Project Name:** Pinky Hit

**Project Category:** Artificial Intelligence / Machine Learning / Computer Vision / Web Development

**Developer:** Yashwanth Raaj

**GitHub Repository:**  
https://github.com/yashwanthraaj1207-ops/Pinky_Hit

**Live Application:**  
https://pinkyhit-steel.vercel.app/

**Backend Service:**  
https://pinky-hit-backend.onrender.com

---

## 📜 License

No open-source license has been specified yet. Until a license is added to the repository, all rights remain with the copyright holder.

---

<p align="center">
  <strong>🏏 PINKY HIT — Where Childhood Meets Artificial Intelligence.</strong>
</p>
