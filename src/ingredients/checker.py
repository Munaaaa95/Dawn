"""Check a product from photos: python src/ingredients/checker.py list.jpg [--package back.jpg] [--avoid "fragrance,lanolin"]

Photos are uploaded to OpenRouter for reading. With --offline, EasyOCR reads them on this computer instead.
"""
import argparse
import json
import re
import time
from functools import lru_cache
from pathlib import Path
from threading import Lock

from rapidfuzz import fuzz

from matcher import fold, items_from, load_flags, load_vocab, scan_label
from vlm_reader import PROMPT_ALL, VLMError, read_label

ROOT = Path(__file__).resolve().parent.parent.parent
FALLBACK_MODEL = "particle-ai/particle-1:free"      # used when the model in .env is unavailable

MESSAGES = {
    "flagged": "Contains a listed flagged ingredient.",
    "no_flags_found": "No listed flagged ingredient found. This does not mean the product is safe.",
    "unreadable": "Part of the ingredient list could not be read. Please retake the photo.",
    "no_ingredient_list": "No ingredient list seen. Please photograph the side that shows it.",
}

# other names printed on labels for things people commonly avoid
GROUPS = {"fragrance": ["fragrance", "parfum", "perfume"]}
GROUPS["perfume"] = GROUPS["parfum"] = GROUPS["fragrance"]

LIGHTENING = re.compile(r"(?i)\b(?:skin[\s-]*)?(?:lighten(?:s|ing|er)?|whiten(?:s|ing|er)?|bleach(?:es|ing)?)\b")
PRECAUTION = re.compile(r"(?i)\b(?:cautions?|warnings?|precautions?|avoid contact|for external use|patch test|discontinue)\b")
NAFDAC_NO = re.compile(r"(?i)NAFDAC[^A-Z0-9]*(?:REG(?:ISTRATION|D)?[^A-Z0-9]*)?(?:(?:NO|NUMBER)[^A-Z0-9]*)?"
                       r"([A-Z0-9]{2}\s?-\s?\d{4,6}[A-Z]?)\b")


def avoid_hits(text, avoid):
    """Items on the label that match the user's own avoid list."""
    out = []
    for wanted in avoid:
        for name in GROUPS.get(wanted.strip().lower(), [wanted]):
            key = fold(name)
            if not key:
                continue
            for item in items_from(text):
                got = fold(item)
                whole = re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", got)
                # "parabens" should find methylparaben
                family = key.rstrip("s") == "paraben" and "paraben" in got
                if whole or family or (len(key) >= 6 and fuzz.ratio(key, got) >= 88):
                    out.append({"avoid": wanted.strip(), "found": item})
    return [h for i, h in enumerate(out) if h not in out[:i]]


def packaging_warnings(text):
    """Red flags in all the text on the pack. They are prompts to look again, not proof of a problem."""
    out = []
    if not NAFDAC_NO.search(text):
        out.append("No NAFDAC registration number seen in these photos. Check the rest of the pack.")
    if LIGHTENING.search(text) and not PRECAUTION.search(text):
        out.append("Skin-lightening claim, but no precautionary statement seen in these photos.")
    return out


def notes_for(text):
    headings = re.findall(r"(?i)\b(inactive|active|other)?\s*ingredients?\b", text)
    if headings and all(h.lower() == "active" for h in headings):
        return ["Only active ingredients were seen. Photograph the inactive or full list too."]
    return []


ocr_lock = Lock()      # EasyOCR handles one photo at a time


@lru_cache(maxsize=1)
def easyocr_model():
    import easyocr
    return easyocr.Reader(["en"], gpu=False, verbose=False)


def read_photo(photo, offline=False, **kw):
    """Try the model in .env, then the fallback model, then EasyOCR on this computer."""
    if not offline:
        for wait in (0, 4, 10):                      # free models are often busy for a few seconds
            time.sleep(wait)
            for model in (None, FALLBACK_MODEL):
                try:
                    return read_label(photo, model=model, timeout=60, **kw)
                except VLMError:
                    continue
    with ocr_lock:
        text = "\n".join(easyocr_model().readtext(str(photo), detail=0, paragraph=True))
    return {"text": text, "model": "easyocr"}


def check_product(photo, package=(), avoid=(), offline=False, read=read_photo):
    index = load_flags(ROOT / "flags" / "prohibited.csv")
    vocab = load_vocab(ROOT / "flags" / "common_ingredients.txt")
    r = read(photo, offline=offline)
    text = r["text"]
    if text.strip().rstrip(".").upper() == "NO INGREDIENT LIST":
        result = {"status": "no_ingredient_list", "readability": 0.0, "hits": []}
    else:
        result = scan_label(text, index, vocab)
    result.update(message=MESSAGES[result["status"]], notes=notes_for(text),
                  avoid=avoid_hits(text, avoid), packaging=[], reader=r["model"], text=text)
    if r["model"] == "easyocr" and not offline:
        result["notes"].append("The online reader was busy, so a weaker offline reader was used. Try again later.")
    if package:
        pack = [read(p, offline=offline, prompt=PROMPT_ALL)["text"] for p in package]
        result["packaging"] = packaging_warnings("\n".join([text, *pack]))
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo", type=Path)
    ap.add_argument("--package", type=Path, nargs="*", default=[], help="photos of the rest of the pack")
    ap.add_argument("--avoid", default="", help="comma-separated ingredients you avoid")
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    print(json.dumps(check_product(a.photo, a.package, [x for x in a.avoid.split(",") if x.strip()], a.offline), indent=1))
