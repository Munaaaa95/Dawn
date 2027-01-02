"""Say which of three concerns a skin photo looks most like, or "unsure". Not a diagnosis."""
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
MODEL_PATH = ROOT / "models" / "classifier.joblib"
BACKBONE = "dinov3_s+dinov3_b"      # two image models side by side; better than either alone
NAMED = ("breakouts", "eczema_dermatitis", "urticaria")     # it also learns "healthy" and "other", but never says them


def unit(X):
    X = np.asarray(X, dtype=np.float32)
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def join(each):
    """One row per photo from several image models, each counting equally."""
    return np.hstack([unit(x) for x in each]) / len(each) ** 0.5


def decide(top, confidence, similarity, threshold, min_similarity):
    """The answer to show, given the likeliest of the three concerns and its chance of being right."""
    if similarity < min_similarity:
        return "not_recognised"
    return str(top) if confidence >= threshold else "unsure"


@lru_cache(maxsize=1)
def load():
    if not MODEL_PATH.exists():
        raise RuntimeError("No saved classifier. Run: python src/classifier/train.py")
    from embed import load as load_backbone
    saved = joblib.load(MODEL_PATH)
    if "backbone" not in saved:
        raise RuntimeError("The saved classifier is from an older version. Run: python src/classifier/train.py")
    return saved, [load_backbone(name) for name in saved["backbone"].split("+")]


def parts(model, x, squares, top):
    """How much each square of the photo pushed the answer towards top, compared with the average square.

    Exact, not an estimate: the photo's numbers are the average of its squares, and every later step is linear
    up to the final score. Weighing top against the model's other guesses is what the "pull" line does.
    """
    scaler, pca, last = (step for _, step in model.steps)
    p = model.predict_proba(x[None])[0]
    pull = last.coef_[list(last.classes_).index(top)] - p @ last.coef_
    each = squares @ (pca.components_.T @ pull / scaler.scale_)
    return each - each.mean()


def heatmap(img, each):
    """A grid of 0 to 1 (1 counted most), and the part of the photo it covers: left, top, width, height.

    The model sees only the middle square of a photo. Squares that pushed against the answer are 0.
    """
    n = int(len(each) ** 0.5)
    each = np.clip(each, 0, None)
    grid = (each / (each.max() or 1)).reshape(n, n).round(2)
    w, h = img.size
    side = min(w, h)
    return {"grid": grid.tolist(), "box": [round(v, 4) for v in ((w - side) / 2 / w, (h - side) / 2 / h, side / w, side / h)]}


def classify(img):
    """img is a PIL image that is already the right way up."""
    saved, models = load()
    seen = [embed([img.convert("RGB")], patches=True) for embed in models]
    x = join([raw for raw, _ in seen])
    # the models use the same grid, and a photo's row is still the average of its squares after joining
    squares = np.hstack([s[0] / np.linalg.norm(raw[0]) for raw, s in seen]) / len(seen) ** 0.5
    p = dict(zip(saved["model"].classes_, saved["model"].predict_proba(x)[0]))
    top = max(NAMED, key=p.get)
    similarity = float(np.sort(saved["reference"].astype(np.float32) @ x[0])[-saved["neighbours"]:].mean())
    answer = decide(top, p[top], similarity, saved["threshold"], saved["min_similarity"])
    looked = None if answer == "not_recognised" else heatmap(
        img, parts(saved["model"], x[0], squares, top))
    return {"answer": answer, "looked": looked, "confidence": round(float(p[top]), 3), "similarity": round(similarity, 3),
            "right_rate": round(saved["right_rate"][answer], 2) if answer in saved["right_rate"] else None}
