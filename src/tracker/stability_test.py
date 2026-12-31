"""Does the score hold steady when only the lighting changes? python src/tracker/stability_test.py

Uses dark marks in one licensed SCIN photo (kept in data/, never committed).
Simulated lighting only: this does not replace photos taken under real lights.
"""
import csv
from itertools import product
from pathlib import Path

import cv2
import numpy as np

from tracker import ROOT, score_mark

PHOTO = ROOT / "data" / "scin_images" / "-141393122114413977.png"
BOX = (90, 200, 470, 530)       # skin area of that photo: x0, y0, x1, y1
RADIUS = 13


def find_marks(img, n=8):
    """Stand-in for a user's taps: the clearest separate dark spots inside BOX."""
    L = cv2.cvtColor(img.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[:, :, 0]
    depth = cv2.GaussianBlur(L, (0, 0), 20) - cv2.GaussianBlur(L, (0, 0), 4)
    x0, y0, x1, y1 = BOX
    allowed = np.zeros(depth.shape, bool)
    allowed[y0:y1, x0:x1] = True
    marks = []
    while len(marks) < n:
        y, x = np.unravel_index(np.argmax(np.where(allowed, depth, -np.inf)), depth.shape)
        marks.append((int(x), int(y)))
        cv2_mask = np.hypot(*(np.indices(depth.shape) - np.array([y, x])[:, None, None])) < 3 * RADIUS
        allowed &= ~cv2_mask
    return marks


def relight(img, gamma, gain, warm, side):
    x = (img.astype(np.float32) / 255) ** gamma * gain
    x[:, :, 2] *= 1 + warm
    x[:, :, 0] *= 1 - warm
    x *= np.linspace(1 - side, 1 + side, img.shape[1])[None, :, None]     # light from one side
    return (np.clip(x, 0, 1) * 255).astype(np.uint8)


def variation(scores, key):
    v = [r[key] for r in scores]
    return round(float(np.std(v) / np.mean(v)), 3) if len(v) > 1 else float("nan")


# gamma changes how the camera draws tones; the other three change the light itself
SETS = {
    "lighting": [(1, *p) for p in product((0.5, 0.7, 0.85, 1, 1.1), (-0.15, 0, 0.15), (0, 0.2))],
    "camera_tone": [(g, 1, 0, 0) for g in (0.7, 0.85, 1, 1.2, 1.4)],
}


def main():
    img = cv2.imread(str(PHOTO))
    marks = [(x, y) for x, y in find_marks(img, 14) if score_mark(img, x, y, RADIUS)["status"] == "ok"]
    rows = []
    for name, changes in SETS.items():
        for m, (x, y) in enumerate(marks):
            s = [score_mark(relight(img, *p), x, y, RADIUS) for p in changes]
            ok = [r for r in s if r["status"] == "ok"]
            rows.append(dict(change=name, mark=m, x=x, y=y, photos=len(s), scored=len(ok),
                             retake=sum(r["status"] == "retake" for r in s),
                             **{f"variation_{k}": variation(ok, k) for k in ("contrast", "lab_contrast", "mark_L")}))
        group = [r for r in rows if r["change"] == name]
        print(name, len(marks), "marks | scored", sum(r["scored"] for r in group), "of", sum(r["photos"] for r in group),
              "| median variation:", {k: round(float(np.nanmedian([r[k] for r in group])), 3)
                                      for k in group[0] if k.startswith("variation")},
              "| worst contrast:", max(r["variation_contrast"] for r in group))
    with open(ROOT / "results" / "tracker_lighting.csv", "w", newline="") as f:
        out = csv.DictWriter(f, rows[0].keys())
        out.writeheader()
        out.writerows(rows)


if __name__ == "__main__":
    main()
