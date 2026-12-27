import cv2

from backend.ai_engine.camera.camera_config import (
    CAMERA_INDEX,
    FRAME_WIDTH,
    FRAME_HEIGHT,
    CAMERA_FPS,
    FLIP_FRAME,
    CAMERA_BACKEND
)


class CameraManager:

    def __init__(self):
        self.camera = None
        self.is_running = False

    def start_camera(self):

        if CAMERA_BACKEND is None:
            self.camera = cv2.VideoCapture(CAMERA_INDEX)
        else:
            self.camera = cv2.VideoCapture(
                CAMERA_INDEX,
                CAMERA_BACKEND
            )

        if not self.camera.isOpened():
            raise RuntimeError("Unable to access the camera.")

        self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
        self.camera.set(cv2.CAP_PROP_FPS, CAMERA_FPS)

        self.is_running = True

        return True

    def get_frame(self):

        if not self.is_running or self.camera is None:
            raise RuntimeError("Camera is not running.")

        success, frame = self.camera.read()

        if not success:
            return None

        if FLIP_FRAME:
            frame = cv2.flip(frame, 1)

        return frame

    def stop_camera(self):

        if self.camera is not None:
            self.camera.release()
            self.camera = None

        self.is_running = False

    def __del__(self):
        self.stop_camera()