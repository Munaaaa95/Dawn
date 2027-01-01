"""Measure how dark a mark is compared with the skin around it, and follow it over time.

The user taps the mark; nothing is detected automatically. Not medical advice.
"""
import csv
from datetime import date
from pathlib import Path

import cv2
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent.parent
HISTORY = ROOT / "data" / "tracker" / "history.csv"      # ignored by git; holds numbers, not photos

CAPTURE_GUIDE = [
    "Use the same spot, distance and angle each time.",
    "Use similar soft, even light. Avoid flash and direct sun.",
    "Keep the camera in focus and leave clear skin around the mark.",
    "Optional: hold a plain white card beside the mark and tap it as well.",
]

MIN_CONTRAST = 0.15     # below this, no distinct mark; a choice, not validated on patients
MIN_CHANGE = 0.20       # relative change below this could be camera processing (about 18% in stability_test.py)


def _patch(img, x, y, half):
    y0, x0 = max(0, int(y - half)), max(0, int(x - half))
    return img[y0:int(y + half) + 1, x0:int(x + half) + 1], x - x0, y - y0


def _light(L):
    """Linear light (0 to 1) for a LAB lightness value."""
    return ((L + 16) / 116) ** 3 if L > 8 else L / 903.3


def correct_with_card(img, x, y, r):
    """Scale each colour channel so the white card at (x, y) becomes neutral and evenly bright."""
    patch, _, _ = _patch(img, x, y, r)
    white = np.median(patch.reshape(-1, 3), axis=0)
    if white.min() < 60 or white.max() >= 254:
        raise ValueError("The white card is too dark or overexposed. Retake the photo.")
    linear = (img / 255.0) ** 2.2 * (0.8 / (white / 255.0) ** 2.2)
    return (np.clip(linear, 0, 1) ** (1 / 2.2) * 255).round().astype(np.uint8)


def score_mark(img, x, y, radius=None, card=None):
    """Score the mark at (x, y) in a BGR image. radius is a circle that just covers the mark.

    contrast = 1 - mark_Y / skin_Y, where Y is linear light: the share of light the mark takes away
    compared with nearby skin. Brighter or dimmer light scales both, so it cancels.
    lab_contrast = (skin_L - mark_L) / skin_L is the earlier formula, kept for comparison.
    status is "ok", "no_distinct_mark" or "retake"; only "ok" scores should be tracked.
    """
    if img is None:
        raise ValueError("The photo could not be opened.")
    h, w = img.shape[:2]
    if not (0 <= x < w and 0 <= y < h):
        raise ValueError("The tapped point is outside the photo.")
    r = radius or 0.03 * min(h, w)
    if r < 4:
        raise ValueError("The mark is too small in this photo. Move closer.")
    if card:
        img = correct_with_card(img, *card)

    patch, cx, cy = _patch(img, x, y, 2.5 * r)
    L = cv2.cvtColor(patch.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[:, :, 0]
    k = max(3, int(r / 4) | 1)
    smooth = cv2.GaussianBlur(L, (k, k), 0)
    yy, xx = np.indices(L.shape)
    dist = np.hypot(xx - cx, yy - cy)
    disc, ring = dist <= r, (dist >= 1.5 * r) & (dist <= 2.5 * r)

    out = dict(status="retake", reason="", contrast=None, lab_contrast=None, mark_L=None, skin_L=None, area_frac=None, mask=None,
               origin=(max(0, int(x - 2.5 * r)), max(0, int(y - 2.5 * r))))
    bright, dark = patch.max(axis=2) >= 254, patch.max(axis=2) <= 12
    if (bright & (disc | ring)).sum() > 0.05 * (disc | ring).sum():
        return {**out, "reason": "Too bright: part of the skin is washed out."}
    ring &= ~dark                                   # blacked-out areas are not skin
    if ring.sum() < 0.5 * np.pi * (2.5 ** 2 - 1.5 ** 2) * r ** 2:
        return {**out, "reason": "Not enough skin around the mark."}
    skin_L = float(np.median(L[ring]))
    if skin_L < 15:
        return {**out, "reason": "Too dark: use more light."}

    # Otsu splits the circle into mark and skin; keep the dark part nearest the tap
    values = np.clip(smooth[disc] * 2.55, 0, 255).astype(np.uint8)
    cut, _ = cv2.threshold(values, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, labels = cv2.connectedComponents((disc & (smooth * 2.55 < cut + 1)).astype(np.uint8))
    nearest = np.where(labels > 0, dist, np.inf)
    mark = labels == labels[np.unravel_index(np.argmin(nearest), dist.shape)]
    mark_L = float(np.median(L[mark]))
    contrast = 1 - _light(mark_L) / _light(skin_L)
    out.update(contrast=contrast, lab_contrast=(skin_L - mark_L) / skin_L, mark_L=mark_L, skin_L=skin_L, area_frac=float(mark.sum() / disc.sum()), mask=mark)
    if contrast < MIN_CONTRAST:
        return {**out, "status": "no_distinct_mark", "reason": "No distinct mark detected."}
    return {**out, "status": "ok"}


def save_score(mark_id, score, day=None, path=HISTORY):
    if score["status"] != "ok":
        raise ValueError(f"Not saved: {score['reason']}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        if new:
            out.writerow(["date", "mark_id", "contrast", "mark_L", "skin_L"])
        out.writerow([(day or date.today()).isoformat(), mark_id] +
                     [round(score[c], 4) for c in ("contrast", "mark_L", "skin_L")])


def load_scores(mark_id, path=HISTORY):
    with open(path, encoding="utf-8") as f:
        return [(date.fromisoformat(r["date"]), float(r["contrast"])) for r in csv.DictReader(f)
                if r["mark_id"] == mark_id]


def trend(scores, min_dates=4, min_change=MIN_CHANGE):
    """Fit a line to (date, contrast) pairs. A direction is given only when it is clear."""
    days = np.array([d.toordinal() for d, _ in scores], float)
    if len(set(days)) < min_dates:
        return {"direction": "not_enough_photos", "needed": min_dates - len(set(days))}
    days -= days.min()
    fit = stats.linregress(days, [c for _, c in scores])
    half = stats.t.ppf(0.975, len(days) - 2) * fit.stderr
    scale = days.max() / fit.intercept
    change, low, high = (float(s * scale) for s in (fit.slope, fit.slope - half, fit.slope + half))
    direction = "no_clear_change"
    if abs(change) >= min_change and (low > 0 or high < 0):
        direction = "fading" if change < 0 else "darkening"
    return {"direction": direction, "change": change, "interval": (low, high), "days": int(days.max())}
