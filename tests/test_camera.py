import unittest
import numpy as np

from backend.ai_engine.camera.camera_manager import CameraManager


class TestCamera(unittest.TestCase):

    def setUp(self):
        self.camera = CameraManager()

    def test_camera_initialization(self):

        try:
            result = self.camera.start_camera()

            self.assertTrue(result)
            self.assertTrue(self.camera.is_running)

        except RuntimeError:
            self.skipTest("Camera is not available.")

        finally:
            self.camera.stop_camera()

    def test_frame_capture(self):

        try:
            self.camera.start_camera()

            frame = self.camera.get_frame()

            self.assertIsNotNone(frame)
            self.assertIsInstance(frame, np.ndarray)
            self.assertEqual(len(frame.shape), 3)

        except RuntimeError:
            self.skipTest("Camera is not available.")

        finally:
            self.camera.stop_camera()

    def test_camera_release(self):

        try:
            self.camera.start_camera()
        except RuntimeError:
            self.skipTest("Camera is not available.")

        self.camera.stop_camera()

        self.assertFalse(self.camera.is_running)
        self.assertIsNone(self.camera.camera)


if __name__ == "__main__":
    unittest.main()