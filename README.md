# 🏏 PINKY HIT — AI-POWERED HAND CRICKET

### Bringing the traditional game of hand cricket into the world of Artificial Intelligence.

<p align="center">
  <strong>Computer Vision | Machine Learning | Python | WebSockets | JavaScript</strong>
</p>

---

## 🌟 About the Project

Remember playing hand cricket with friends during school breaks?

Showing fingers, predicting numbers, celebrating boundaries, and arguing over whether someone was OUT?

**Pinky Hit brings that nostalgic experience into a digital world using Artificial Intelligence.**

Pinky Hit is an AI-powered hand cricket application that combines Computer Vision, Machine Learning, and interactive web technologies to create an intelligent virtual cricket opponent.

Instead of manually selecting numbers, players can use their hands in front of a camera. The system analyses hand gestures, recognises the displayed number, and processes the game in real time.

Our goal is simple:

**Make a traditional childhood game smarter, more interactive, and accessible through a web browser.**

---

## 🎯 Project Objectives

- Transform traditional hand cricket into an AI-powered digital experience.
- Recognise hand gestures using Computer Vision.
- Train a Machine Learning model to classify hand gestures.
- Develop an intelligent AI cricket opponent.
- Implement real-time communication between the frontend and backend.
- Create an engaging gaming experience with animations, sound effects, and interactive elements.
- Make the application accessible through public web deployment.

---

## ✨ Features

### 🖐️ AI Hand Gesture Recognition
- Detects and processes hand gestures.
- Extracts relevant hand features.
- Recognises displayed cricket numbers using a trained Machine Learning model.

### 🧠 Machine Learning
- KNN-based gesture classification.
- Data preprocessing and feature extraction.
- Data scaling and imputation.
- Model evaluation and prediction.

### 🤖 Intelligent AI Opponent
- AI-controlled cricket opponent.
- Difficulty management.
- Strategy-based gameplay decisions.

### 🏏 Cricket Game Engine
- Toss mechanism.
- Batting and bowling innings.
- Run calculation.
- Wicket detection.
- Scoreboard management.
- Match result calculation.

### 🎮 Interactive Frontend
- Custom game interface.
- Character animations.
- Ball and scoring animations.
- Sound effects and background music.
- Game transitions and announcements.

### 🔌 Real-Time Communication
- WebSocket-based communication.
- Frontend and backend integration.
- Live gesture prediction and game updates.

---

## 🏗️ System Architecture

Pinky Hit follows a modular architecture that separates the browser interface, AI processing, and game management.

```text
                  PLAYER
                    |
                    v
             FRONTEND (BROWSER)
          HTML + CSS + JavaScript
                    |
             Browser Camera
                    |
                    v
              WEBSOCKET
                    |
                    v
             PYTHON BACKEND
                    |
          +---------+---------+
          |         |         |
          v         v         v
       AI ENGINE  GAME LOGIC  AI OPPONENT
          |         |         |
          v         v         v
       GESTURE    SCORE      STRATEGY
      PREDICTION  MANAGER    ENGINE
          |         |         |
          +---------+---------+
                    |
                    v
             GAME RESULT
                    |
                    v
              FRONTEND UI
```

### Main Components

| Component | Responsibility |
|---|---|
| AI Engine | Hand detection and gesture recognition |
| Machine Learning | Gesture classification |
| AI Opponent | Intelligent cricket decisions |
| Game Logic | Rules, innings and scoring |
| Communication | Backend and WebSocket management |
| Frontend | User interface and game animations |

---

## 🛠️ Technology Stack

### Programming Languages
- Python
- JavaScript
- HTML5
- CSS3

### Artificial Intelligence & Computer Vision
- OpenCV
- cvzone (where used by the camera/vision implementation)
- NumPy
- Pandas
- Scikit-learn

### Machine Learning
- K-Nearest Neighbors (KNN)
- Data preprocessing
- Feature extraction
- Feature scaling
- Missing-value imputation
- Model evaluation

### Backend
- Python
- WebSockets
- ASGI server (according to the configured backend implementation)

### Frontend
- HTML
- CSS
- JavaScript
- Browser Camera API

### Deployment
- GitHub — Source code management
- Vercel — Frontend hosting
- Render — Python backend hosting

---

## 📂 Project Structure

```text
Pinky_Hit/
│
├── frontend/
│   ├── index.html
│   ├── css/
│   ├── js/
│   ├── assets/
│   │   ├── backgrounds/
│   │   ├── characters/
│   │   ├── effects/
│   │   ├── images/
│   │   ├── icons/
│   │   └── sound/
│   └── vercel.json
│
├── backend/
│   ├── ai_engine/
│   │   ├── camera/
│   │   ├── vision/
│   │   ├── machine_learning/
│   │   └── models/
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
│   │   ├── match_manager.py
│   │   └── game_config.py
│   │
│   ├── communication/
│   │   ├── server.py
│   │   ├── websocket_manager.py
│   │   ├── game_controller.py
│   │   ├── vision_game_bridge.py
│   │   └── main.py
│   │
│   └── requirements.txt
│
├── dataset/
│   ├── raw/
│   └── processed/
│
├── tests/
│
├── README.md
├── DEPLOYMENT.md
└── .gitignore
```

*Note: This structure represents the intended deployment layout. Keep actual file locations consistent with the final repository.*

---

## ⚙️ How the AI Works

The AI processing pipeline consists of multiple stages.

### 1. Image Acquisition

The player's camera captures hand images through the browser.

### 2. Hand Detection

The vision system identifies the hand in the captured image.

### 3. Landmark Extraction

Relevant hand landmarks are extracted for further processing.

### 4. Feature Extraction

The extracted information is transformed into numerical features suitable for Machine Learning.

### 5. Data Preprocessing

The feature data is processed using the configured preprocessing pipeline, including scaling and imputation.

### 6. Gesture Classification

The trained KNN model predicts the hand gesture and corresponding cricket number.

### 7. Game Processing

The recognised number is passed to the game engine, where cricket rules, scores, innings, and wickets are evaluated.

### 8. Result Display

The frontend receives the game updates and displays the result using its scoreboard, animations, and sound effects.

---

## 💻 Running the Project Locally

Follow these steps to run Pinky Hit on your computer.

### Prerequisites

Install the following:

- Python 3.10 or the Python version supported by the project's dependencies.
- Git
- A modern web browser.
- A working webcam.

### Step 1: Clone the Repository

```bash
git clone https://github.com/yashwanthraaj1207-ops/Pinky_Hit.git

cd Pinky_Hit
```

### Step 2: Create a Virtual Environment

Windows:

```bash
python -m venv venv

venv\Scripts\activate
```

Linux / macOS:

```bash
python3 -m venv venv

source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r backend/requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file if the backend requires environment configuration.

Configure the local frontend and backend URLs according to the project's settings.

Never commit secrets or credentials.

### Step 5: Start the Backend

Open Terminal 1:

```bash
cd backend
```

Start the Python server using the actual application entry point.

For example, if the application exports an ASGI object named `app` from `communication.main`:

```bash
uvicorn communication.main:app --host 127.0.0.1 --port 8000 --reload
```

The exact command must match the actual backend entry point.

### Step 6: Start the Frontend

Open Terminal 2:

```bash
cd frontend
```

For a plain HTML, CSS, and JavaScript frontend:

```bash
python -m http.server 5500
```

### Step 7: Open the Application

Visit:

```text
http://localhost:5500
```

Allow camera permission when prompted.

Ensure the frontend WebSocket configuration points to the local backend.

---

## ☁️ Deployment Architecture

Pinky Hit is designed for deployment using a single GitHub repository and two independent hosting platforms.

### Frontend — Vercel

The frontend is deployed from the `frontend/` directory.

Responsibilities:

- Hosting the website.
- Serving HTML, CSS, JavaScript, and assets.
- Browser camera access.
- Connecting to the backend.

### Backend — Render

The Python backend is deployed as a persistent web service.

Responsibilities:

- AI processing.
- Hand gesture prediction.
- Game logic.
- AI opponent.
- WebSocket communication.

### Communication

The frontend communicates with the backend through secure WebSocket connections using `WSS` in production.

The browser captures the player's camera input and transmits the required data to the backend.

For detailed deployment instructions, refer to `DEPLOYMENT.md`.

---

## 🧪 Testing

The project includes tests for important application components.

Testing areas include:

- Camera processing.
- Hand detection.
- Feature extraction.
- KNN prediction.
- Game logic.
- Innings management.
- Score management.
- Match management.
- AI opponent.
- Difficulty management.
- Game controller.
- WebSocket manager.
- Backend server.

Run the tests using:

```bash
pytest tests/
```

---

## 🔮 Future Enhancements

- Multiplayer hand cricket.
- Improved gesture recognition accuracy.
- Additional AI difficulty levels.
- Advanced AI opponent strategies.
- Player statistics and match history.
- Leaderboards.
- Improved mobile responsiveness.
- Performance optimisation for real-time inference.
- Cloud-based model improvements.

---

## ❤️ The Story Behind Pinky Hit

Every great project begins with a simple idea.

Hand cricket was never just about numbers. It was about friendship, competition, quick decisions, and unforgettable childhood memories.

We wanted to bring that experience into a modern digital environment.

Instead of clicking buttons to select numbers, why not let players use their actual hands?

That question became the foundation of Pinky Hit.

Through Computer Vision, Machine Learning, and software engineering, we are turning a familiar childhood game into an interactive AI-powered experience.

**Built with curiosity, creativity, and a love for cricket.**

---

## 👨‍💻 Project Information

**Project Name:** Pinky Hit

**Category:** Artificial Intelligence / Machine Learning / Computer Vision / Web Development

**Repository:**  
https://github.com/yashwanthraaj1207-ops/Pinky_Hit

**Developer:** Yashwanth Raaj

---

## 📜 License

Add the project's chosen open-source license here before publishing. Until a license is selected, all rights remain with the copyright holder.

---

<p align="center">
  <strong>🏏 PINKY HIT — Where Childhood Meets Artificial Intelligence.</strong>
</p>
