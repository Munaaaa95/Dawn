import io
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "api"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import main
from classifier import decide
from test_tracker import skin

client = TestClient(main.app)


def photo(img=None, fmt="PNG", **kw):
    img = Image.fromarray(skin()[:, :, ::-1]) if img is None else img
    f = io.BytesIO()
    img.save(f, fmt, **kw)
    return ("p", f.getvalue(), "image/png")


class TestDecide(unittest.TestCase):
    def test_answers(self):
        for args, expected in [(("breakouts", .9, .8), "breakouts"), (("breakouts", .5, .8), "unsure"),
                               (("breakouts", .55, .8), "breakouts"), (("breakouts", .9, .3), "not_recognised")]:
            with self.subTest(args=args):
                self.assertEqual(decide(*args, 0.55, 0.6), expected)


class TestApi(unittest.TestCase):
    def test_bad_files(self):
        for url in ("/api/analyse", "/api/ingredients"):
            self.assertEqual(client.post(url, files={"photo": ("a.jpg", b"not a photo")}).status_code, 415)
            self.assertEqual(client.post(url).status_code, 422)
        with mock.patch.object(main, "MAX_BYTES", 10):
            self.assertEqual(client.post("/api/analyse", files={"photo": photo()}).status_code, 413)

    def test_classifier_not_set_up(self):
        with mock.patch.object(main.classifier, "classify", side_effect=RuntimeError("x")):
            self.assertEqual(client.post("/api/analyse", files={"photo": photo()}).status_code, 503)

    def test_ingredients_cleans_up_and_drops_metadata(self):
        seen = {}

        def fake(first, rest, avoid, offline):
            seen.update(path=first, rest=len(rest), avoid=avoid, offline=offline, exif=len(Image.open(first).getexif()))
            return {"status": "no_flags_found"}
        exif = Image.Exif()
        exif[271] = "phone"
        shot = photo(fmt="JPEG", exif=exif)
        with mock.patch.object(main.checker, "check_product", fake):
            r = client.post("/api/ingredients", files=[("photo", shot), ("package", shot)],
                            data={"avoid": "lanolin, ,urea", "offline": "true"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual((seen["rest"], seen["avoid"], seen["offline"], seen["exif"]), (1, ["lanolin", "urea"], True, 0))
        self.assertFalse(seen["path"].exists())

    def test_track_score_outline_surrounds_mark(self):
        r = client.post("/api/track/score", files={"photo": photo()}, data={"x": .5, "y": .5, "radius": .06}).json()
        self.assertEqual(r["status"], "ok")
        xs, ys = np.array(r["outline"]).T
        for v in (xs, ys):
            self.assertAlmostEqual(v.min(), 0.46, delta=0.01)
            self.assertAlmostEqual(v.max(), 0.54, delta=0.01)

    def test_track_bad_input(self):
        for data in ({"x": 2, "y": .5, "radius": .06}, {"x": .5, "y": .5, "radius": .001}):
            self.assertEqual(client.post("/api/track/score", files={"photo": photo()}, data=data).status_code, 422)

    def test_trend(self):
        s = [{"date": f"2027-01-{d:02d}", "contrast": c} for d, c in ((1, .4), (8, .36), (15, .32), (22, .28))]
        self.assertEqual(client.post("/api/track/trend", json=s).json()["direction"], "fading")
        self.assertEqual(client.post("/api/track/trend", json=s[:2]).json()["needed"], 2)
        self.assertEqual(client.post("/api/track/trend", json=[]).json()["direction"], "not_enough_photos")


if __name__ == "__main__":
    unittest.main()
