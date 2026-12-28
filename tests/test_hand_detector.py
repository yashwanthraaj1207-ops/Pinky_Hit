import unittest
import numpy as np

from backend.ai_engine.vision.hand_detector import HandDetector


class TestHandDetector(unittest.TestCase):

    def setUp(self):
        self.detector = HandDetector()

    def test_detector_initialization(self):

        self.assertIsNotNone(self.detector.hands)
        self.assertIsNotNone(self.detector.mp_hands)

    def test_detect_hands_with_invalid_input(self):

        with self.assertRaises(ValueError):
            self.detector.detect_hands(None)

    def test_detect_hands_with_valid_input(self):

        blank_image = np.zeros(
            (480, 640, 3),
            dtype=np.uint8
        )

        results = self.detector.detect_hands(blank_image)

        self.assertIsNotNone(results)

    def test_close_detector(self):

        self.detector.close()

        self.assertIsNotNone(self.detector)

    def tearDown(self):

        self.detector.close()


if __name__ == "__main__":
    unittest.main()