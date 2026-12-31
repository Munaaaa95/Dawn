"""Score a reader plus the matcher on the 40 synthetic labels made in src/notebooks1.ipynb.

python src/ingredients/score_synthetic.py easyocr
python src/ingredients/score_synthetic.py particle-ai/particle-1:free      (uploads the images)
Readings are cached in data/vlm_text. Use --shard 0/2 and 1/2 to read in two processes.
"""
import argparse
import random
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from compare_readers import OUT, ROOT, cached, easyocr_reader, read_with_retry
from matcher import load_flags, load_vocab, scan_label
from vlm_reader import VLMError

FLAGGED = {"Hydroquinone": "hydroquinone", "Mercurous Chloride": "mercury",
           "Clobetasol Propionate": "clobetasol propionate", "Betamethasone": "betamethasone",
           "Calomel": "mercury", "Ammoniated Mercury": "mercury"}


def planted():
    """Repeat the notebook's random draws (seed 0) to recover what was put on each label."""
    rng, out = random.Random(0), []
    for i in range(40):
        rng.sample(range(20), 10)
        name = None
        if i % 2 == 0:
            name = rng.choice(list(FLAGGED))
            rng.randint(2, 9)
        for options in ([16, 20, 26], [0, 0.8, 1.5], [-4, -2, 0, 2, 4]):
            rng.choice(options)
        out.append(name)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reader", help="easyocr or an OpenRouter model")
    ap.add_argument("--shard", default="0/1")
    a = ap.parse_args()
    k, n = map(int, a.shard.split("/"))
    tag = re.sub(r"[^A-Za-z0-9.]+", "-", a.reader)
    is_ocr = a.reader == "easyocr"
    read = easyocr_reader() if is_ocr else lambda p: read_with_retry(p, a.reader)
    index = load_flags(ROOT / "flags" / "prohibited.csv")
    vocab = load_vocab(ROOT / "flags" / "common_ingredients.txt")

    def one(i):
        try:
            return cached(OUT / f"synthetic_label_{i:02d}.{tag}.json",
                          lambda: read(ROOT / "data" / "synthetic_labels" / f"label_{i:02d}.png"))
        except VLMError as e:
            return {"error": str(e)[:160]}

    ids, truth, counts = list(range(k, 40, n)), planted(), Counter()
    with ThreadPoolExecutor(max_workers=1 if is_ocr else 4) as pool:
        for i, r in zip(ids, pool.map(one, ids)):
            kind = "planted" if truth[i] else "clean"
            if "error" in r:
                counts[kind, "not read"] += 1
                print(f"label_{i:02d} not read: {r['error']}")
                continue
            s = scan_label(r["text"], index, vocab)
            status, found = s["status"], {h["flag"] for h in s["hits"]}
            if status == "flagged" and found != {FLAGGED.get(truth[i])}:
                status = "wrong flag"
            counts[kind, status] += 1
            if truth[i] and status != "flagged":
                print(f"label_{i:02d} {truth[i]}: {status}")
    for key in sorted(counts):
        print(*key, counts[key])


if __name__ == "__main__":
    main()
