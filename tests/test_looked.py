import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "classifier"))

from classifier import heatmap, parts


class TestLooked(unittest.TestCase):
    def test_the_square_that_carries_the_class_counts_most(self):
        rng = np.random.default_rng(0)
        y = np.repeat(["a", "b", "c"], 60)
        X = rng.normal(size=(180, 12)) + 4 * np.eye(3, 12)[np.repeat([0, 1, 2], 60)]
        model = make_pipeline(StandardScaler(), PCA(8, random_state=0), LogisticRegression()).fit(X, y)
        squares = rng.normal(size=(16, 12)) * 0.1
        squares[6, 1] += 30         # square 6 carries class "b"
        each = parts(model, squares.mean(0), squares, "b")
        self.assertEqual(each.argmax(), 6)
        self.assertAlmostEqual(each.sum(), 0)

    def test_wide_photo_only_covers_the_middle(self):
        m = heatmap(Image.new("RGB", (400, 200)), np.array([-1, 0, 1, 2.]))
        self.assertEqual(m, {"grid": [[0, 0], [.5, 1]], "box": [.25, 0, .5, 1]})


if __name__ == "__main__":
    unittest.main()
