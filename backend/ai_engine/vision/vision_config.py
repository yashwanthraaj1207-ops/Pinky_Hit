"""
Vision Configuration Module
"""

# Hand Detection Settings
MAX_HANDS = 1

MIN_DETECTION_CONFIDENCE = 0.7
MIN_TRACKING_CONFIDENCE = 0.7

# Landmark Settings
LANDMARK_COUNT = 21
LANDMARK_COORDINATES = 3

# Gesture Recognition Settings
TOTAL_GESTURES = 11
VALID_GESTURES = list(range(1, 12))

# Gesture Stabilization Settings
REQUIRED_STABLE_FRAMES = 10
CONFIDENCE_THRESHOLD = 0.75

# Image Processing Settings
RGB_COLOR_MODE = True

# Display Settings
SHOW_LANDMARKS = True
SHOW_PREDICTION = True
WINDOW_NAME = "Hand Cricket AI"