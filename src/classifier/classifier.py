"""Say which of three concerns a skin photo looks most like, or "unsure". Not a diagnosis."""
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
MODEL_PATH = ROOT / "models" / "classifier.joblib"
BACKBONE = "dinov3_s"
NAMED = ("breakouts", "eczema_dermatitis", "urticaria")     # it also learns "healthy" and "other", but never says them


def unit(X):
    X = np.asarray(X, dtype=np.float32)
    return X / np.linalg.norm(X, axis=1, keepdims=True)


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
    return saved, load_backbone(saved["backbone"])


def classify(img):
    """img is a PIL image that is already the right way up."""
    saved, embed = load()
    x = unit(embed([img.convert("RGB")]))
    p = dict(zip(saved["model"].classes_, saved["model"].predict_proba(x)[0]))
    top = max(NAMED, key=p.get)
    similarity = float(np.sort(saved["reference"].astype(np.float32) @ x[0])[-saved["neighbours"]:].mean())
    answer = decide(top, p[top], similarity, saved["threshold"], saved["min_similarity"])
    return {"answer": answer, "confidence": round(float(p[top]), 3), "similarity": round(similarity, 3),
            "right_rate": round(saved["right_rate"][answer], 2) if answer in saved["right_rate"] else None}
