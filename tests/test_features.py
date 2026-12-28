import unittest
import numpy as np

from backend.ai_engine.vision.feature_extractor import FeatureExtractor


class TestFeatureExtractor(unittest.TestCase):

    def setUp(self):

        self.extractor = FeatureExtractor()

        self.landmarks = np.random.rand(
            21, 3
        ).astype(np.float32)

    def test_extract_features(self):

        features = self.extractor.extract_features(
            self.landmarks
        )

        self.assertEqual(features.shape, (63,))

    def test_calculate_finger_distances(self):

        distances = self.extractor.calculate_finger_distances(
            self.landmarks
        )

        self.assertEqual(distances.shape, (5,))

    def test_get_feature_vector(self):

        features = self.extractor.get_feature_vector(
            self.landmarks
        )

        self.assertEqual(features.shape, (68,))

    def test_invalid_landmark_shape(self):

        invalid_landmarks = np.random.rand(
            10, 3
        )

        with self.assertRaises(ValueError):

            self.extractor.extract_features(
                invalid_landmarks
            )

    def test_none_input(self):

        self.assertIsNone(
            self.extractor.extract_features(None)
        )

        self.assertIsNone(
            self.extractor.calculate_finger_distances(None)
        )

        self.assertIsNone(
            self.extractor.get_feature_vector(None)
        )


if __name__ == "__main__":

    unittest.main()