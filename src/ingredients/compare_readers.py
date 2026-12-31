"""Read the same label photos with EasyOCR and the vision model, and compare the results.

Run from the repo root: python src/ingredients/compare_readers.py [photos] [--model NAME]
Uploads each photo to OpenRouter. Transcriptions are kept in data/vlm_text (ignored by git),
and photos that already have one are not read again.
"""
import argparse
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from matcher import load_flags, load_vocab, scan_label
from vlm_reader import VLMError, load_env, read_label

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "vlm_text"


def cached(path, read):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    result = read()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def read_with_retry(photo, model=None, tries=3, wait=5):
    """Free models are often rate limited, so try again briefly on HTTP 429 or 5xx."""
    for attempt in range(tries):
        try:
            return read_label(photo, model=model, timeout=50)
        except VLMError as e:
            if attempt == tries - 1 or not str(e).startswith(("HTTP 429", "HTTP 5")):
                raise
            time.sleep(wait * (attempt + 1))


def easyocr_reader():
    ocr = None

    def read(photo):
        nonlocal ocr
        if ocr is None:
            import easyocr
            ocr = easyocr.Reader(["en"], gpu=False, verbose=False)
        return {"text": "\n".join(ocr.readtext(str(photo), detail=0, paragraph=True)), "model": "easyocr"}
    return read


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photos", nargs="*", type=Path, help="photos to read (default: data/labels_small)")
    ap.add_argument("--model", help="OpenRouter model (default: VLM_MODEL in .env)")
    args = ap.parse_args()
    photos = args.photos or sorted((ROOT / "data" / "labels_small").glob("*.jpg"))
    load_env()
    model = args.model or os.environ.get("VLM_MODEL", "")
    tag = re.sub(r"[^A-Za-z0-9.]+", "-", model)
    index = load_flags(ROOT / "flags" / "prohibited.csv")
    vocab = load_vocab(ROOT / "flags" / "common_ingredients.txt")

    def show(photo, name, get_result):
        try:
            r = get_result()
        except VLMError as e:
            print(f"{photo.name:14} {name:8} FAILED {str(e)[:200]}", flush=True)
            return
        s = scan_label(r["text"], index, vocab)
        flags = ", ".join(h["flag"] for h in s["hits"]) or "-"
        print(f"{photo.name:14} {name:8} {s['status']:15} readability={s['readability']:.2f} "
              f"flags={flags} model={r['model']}", flush=True)

    def out(photo, name):
        return OUT / f"{photo.parent.name}_{photo.stem}.{name}.json"

    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {p: pool.submit(cached, out(p, tag), lambda p=p: read_with_retry(p, model)) for p in photos}
        ocr = easyocr_reader()
        for p in photos:
            show(p, "easyocr", lambda: cached(out(p, "easyocr"), lambda: ocr(p)))
            show(p, "vlm", jobs[p].result)


if __name__ == "__main__":
    main()
