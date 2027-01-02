"""API for the app: python src/api/main.py      (http://127.0.0.1:8010, docs at /docs)

Photos are processed in memory or in a temporary file that is deleted straight away. The one exception is a
mark photo that a signed-in person chooses to keep (accounts.py).
"""
import io
import os
import sys
import tempfile
from datetime import date
from pathlib import Path
from threading import Lock, Thread
from typing import Annotated

import cv2
import numpy as np
import torchvision  # noqa: F401  loaded once here: two requests importing it together can crash
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "src" / d) for d in ("classifier", "ingredients", "tracker")]

import accounts  # noqa: E402
import checker  # noqa: E402
import classifier  # noqa: E402
import tracker  # noqa: E402

MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELS = Image.MAX_IMAGE_PIXELS = 60_000_000
app = FastAPI(title="Dawn API", description="Research project. Not medical advice.")
heavy = Lock()      # one model run at a time, so a small computer is not overloaded


def open_photo(upload, max_side):
    data = upload.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "That photo is over 15 MB. Please choose a smaller one.")
    try:
        img = Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"])
        if img.width * img.height > MAX_PIXELS:
            raise HTTPException(413, "That photo has too many pixels. Please choose a smaller one.")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(415, "That file could not be opened. Please use a JPG, PNG or WebP photo.") from e
    img.thumbnail((max_side, max_side))
    return img


@app.get("/api/health")
def health():
    return {"ok": True, "classifier_ready": classifier.MODEL_PATH.exists()}


@app.post("/api/analyse")
def analyse(photo: Annotated[UploadFile, File()]):
    img = open_photo(photo, 1600)
    try:
        with heavy:
            return classifier.classify(img)
    except RuntimeError as e:
        raise HTTPException(503, "The classifier has not been set up yet.") from e


@app.post("/api/ingredients")
def ingredients(photo: Annotated[UploadFile, File()],
                package: Annotated[list[UploadFile], File()] = [],
                avoid: Annotated[str, Form(max_length=500)] = "",
                offline: Annotated[bool, Form()] = False):
    if len(package) > 4:
        raise HTTPException(422, "Please add at most 4 photos of the rest of the pack.")
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for i, upload in enumerate([photo, *package]):
            paths.append(Path(d) / f"{i}.jpg")
            open_photo(upload, 1600).save(paths[-1], quality=92)     # a new file, so location data is dropped
        return checker.check_product(paths[0], paths[1:], [a for a in avoid.split(",") if a.strip()], offline)


@app.post("/api/track/score")
def track_score(photo: Annotated[UploadFile, File()],
                x: Annotated[float, Form(ge=0, lt=1)], y: Annotated[float, Form(ge=0, lt=1)],
                radius: Annotated[float, Form(gt=0, le=0.25)]):
    """x and y are fractions of the width and height; radius is a fraction of the shorter side."""
    return measure(open_photo(photo, 2400), x, y, radius)


def measure(photo, x, y, radius):
    img = cv2.cvtColor(np.asarray(photo), cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    try:
        s = tracker.score_mark(img, x * w, y * h, radius * min(h, w))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    mask, origin = s.pop("mask"), s.pop("origin")
    outline = []
    if mask is not None:
        shapes, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        biggest = max(shapes, key=len)[:, 0, :] + 0.5
        outline = [[round((px + origin[0]) / w, 5), round((py + origin[1]) / h, 5)] for px, py in biggest.tolist()]
    return {**s, "outline": outline}


class Score(BaseModel):
    date: date
    contrast: float = Field(gt=0, lt=1)


@app.post("/api/track/trend")
def track_trend(scores: Annotated[list[Score], Field(max_length=1000)]):
    return tracker.trend([(s.date, s.contrast) for s in scores])


app.include_router(accounts.routes(open_photo, measure))


def warm_up():
    """Load the skin model while the app starts, so the first photo doesn't have to wait for it."""
    try:
        with heavy:
            classifier.classify(Image.new("RGB", (224, 224)))
    except Exception as e:      # the other tools still work, and a skin photo will try again
        print(f"The skin model was not loaded early: {e}", file=sys.stderr)


if __name__ == "__main__":
    import uvicorn
    Thread(target=warm_up, daemon=True).start()
    if os.environ.get("STOP_WITH_PARENT"):
        Thread(target=lambda: (sys.stdin.buffer.read(), os._exit(0)), daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("API_PORT", 8010)))
