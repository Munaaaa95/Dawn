import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "tracker"))

from tracker import load_scores, save_score, score_mark, trend

SKINS = {"light": (170, 195, 230), "medium": (95, 135, 185), "dark": (45, 65, 95)}


def skin(tone="medium", darkness=0.6, size=12, noise=3, side=0.0):
    """Drawn skin (BGR) with one round mark at (150, 150)."""
    img = np.ones((300, 300, 3), np.float32) * SKINS[tone]
    m = np.zeros((300, 300), np.float32)
    cv2.circle(m, (150, 150), size, 1, -1)
    img *= 1 - (1 - darkness) * cv2.GaussianBlur(m, (5, 5), 0)[:, :, None]
    img *= np.linspace(1 - side, 1 + side, 300)[None, :, None]
    img += np.random.default_rng(0).normal(0, noise, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


class TestScore(unittest.TestCase):
    def test_mark_found_on_every_tone(self):
        for tone in SKINS:
            with self.subTest(tone=tone):
                s = score_mark(skin(tone), 150, 150, 18)
                self.assertEqual(s["status"], "ok")
                self.assertAlmostEqual(s["area_frac"], (12 / 18) ** 2, delta=0.1)

    def test_no_mark(self):
        for tone in SKINS:
            for side in (0, 0.2):
                with self.subTest(tone=tone, side=side):
                    self.assertEqual(score_mark(skin(tone, 1.0, side=side), 150, 150, 18)["status"], "no_distinct_mark")

    def test_slightly_missed_tap(self):
        a, b = (score_mark(skin(), 150 + d, 150 - d, 18)["contrast"] for d in (0, 4))
        self.assertAlmostEqual(a, b, delta=0.02)

    def test_lighter_mark_scores_lower(self):
        c = [score_mark(skin(darkness=d), 150, 150, 18)["contrast"] for d in (0.5, 0.65, 0.8)]
        self.assertTrue(c[0] > c[1] > c[2])

    def test_bad_photos(self):
        white = np.full((300, 300, 3), 255, np.uint8)
        self.assertEqual(score_mark(white, 150, 150, 18)["status"], "retake")
        self.assertEqual(score_mark(white // 40, 150, 150, 18)["status"], "retake")
        self.assertEqual(score_mark(skin(), 2, 2, 18)["status"], "retake")
        for args in ((None, 1, 1), (skin(), 900, 10), (skin(), 150, 150, 2)):
            with self.assertRaises(ValueError):
                score_mark(*args)

    def test_white_card_undoes_colour_cast(self):
        img = skin()
        img[10:60, 10:60] = 220
        tinted = (img * np.array([0.7, 0.9, 1.0])).astype(np.uint8)
        a, b = (score_mark(i, 150, 150, 18, card=(35, 35, 10)) for i in (img, tinted))
        self.assertAlmostEqual(a["skin_L"], b["skin_L"], delta=1.5)
        img[10:60, 10:60] = 255
        with self.assertRaises(ValueError):
            score_mark(img, 150, 150, 18, card=(35, 35, 10))


class TestTrend(unittest.TestCase):
    def series(self, values):
        return [(date(2027, 1, 1) + timedelta(weeks=i), v) for i, v in enumerate(values)]

    def test_directions(self):
        for values, expected in [((.40, .36, .33, .29, .26), "fading"), ((.26, .29, .33, .36, .40), "darkening"),
                                 ((.40, .31, .42, .33, .39), "no_clear_change"), ((.40, .398, .396, .394), "no_clear_change"),
                                 ((.40, .30), "not_enough_photos")]:
            with self.subTest(values=values):
                self.assertEqual(trend(self.series(values))["direction"], expected)

    def test_photos_to_trend(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "h.csv"
            for i, darkness in enumerate((0.5, 0.58, 0.66, 0.74, 0.8)):
                save_score("cheek", score_mark(skin(darkness=darkness), 150, 150, 18), date(2027, 1, 1 + 7 * i), path)
            self.assertEqual(trend(load_scores("cheek", path))["direction"], "fading")
            self.assertEqual(load_scores("other", path), [])
            with self.assertRaises(ValueError):
                save_score("cheek", score_mark(skin(darkness=1.0), 150, 150, 18), path=path)


if __name__ == "__main__":
    unittest.main()
