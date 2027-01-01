"""Choose the SCIN photos used by the classifier and download any that are missing.

python src/classifier/data.py      (writes data/scin_photos.csv; photos go to data/scin_images)

role "core": the 978 photos from the first experiments. All scores are measured on these.
role "extra_photo": further photos of the same cases, for training only.
role "extra_case": cases whose labels agree on a class only after grouping, for training only.
role "other": every case where a different condition has most of the weight.
"""
import ast
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data"
PHOTOS = DATA / "scin_photos.csv"
BUCKET = "https://storage.googleapis.com/dx-scin-public-data/"
CLASSES = {
    "Eczema": "eczema_dermatitis", "Allergic Contact Dermatitis": "eczema_dermatitis",
    "Irritant Contact Dermatitis": "eczema_dermatitis", "Urticaria": "urticaria",
    "Folliculitis": "breakouts", "Acne": "breakouts",
}


def grouped_label(text):
    """The class with at least half of the dermatologists' weight, plus the top condition's name."""
    weights = ast.literal_eval(text) if isinstance(text, str) else {}
    if not weights:
        return None, None
    totals = Counter()
    for name, w in weights.items():
        totals[CLASSES.get(name, "other")] += w
    label, w = totals.most_common(1)[0]
    return (label if w >= 0.5 else None), max(weights, key=weights.get)


def choose():
    text = {"case_id": str}
    core = pd.read_csv(DATA / "scin_classes.csv", dtype=text)
    cases = pd.read_csv(DATA / "scin_meta" / "scin_cases.csv", dtype=text)
    cases = cases.merge(pd.read_csv(DATA / "scin_meta" / "scin_labels.csv", dtype=text), on="case_id")
    cases[["grouped", "condition"]] = [grouped_label(t) for t in cases["weighted_skin_condition_label"]]
    tone = cases["monk_skin_tone_label_us"]
    cases["tone2"] = tone.map(lambda t: None if pd.isna(t) else "light (MST 1-3)" if t <= 3 else "medium-dark (MST 4-10)")
    info = cases.set_index("case_id")

    rows = [dict(case_id=c, photo=c, label=l, tone2=t, role="core", path=p)
            for c, l, t, p in core[["case_id", "label", "tone2", "image_1_path"]].itertuples(index=False)]
    for c, l, t in core[["case_id", "label", "tone2"]].itertuples(index=False):
        rows += [dict(case_id=c, photo=f"{c}_{n}", label=l, tone2=t, role="extra_photo", path=info.at[c, f"image_{n}_path"])
                 for n in (2, 3) if isinstance(info.at[c, f"image_{n}_path"], str)]
    rest = cases[~cases["case_id"].isin(core["case_id"]) & (cases["related_category"] != "LOOKS_HEALTHY")
                 & cases["image_1_path"].notna()]
    other = rest[rest["grouped"] == "other"]
    more = rest[rest["grouped"].notna() & (rest["grouped"] != "other")]
    for role, group in (("extra_case", more), ("other", other)):
        rows += [dict(case_id=r.case_id, photo=r.case_id, label=r.grouped, tone2=r.tone2, role=role, path=r.image_1_path)
                 for r in group.itertuples()]
    d = pd.DataFrame(rows)
    d["condition"] = d["case_id"].map(info["condition"])
    return d


def fetch(row):
    dest = DATA / "scin_images" / f"{row.photo}{Path(row.path).suffix or '.png'}"
    if dest.exists():
        return "cached"
    part = dest.with_suffix(".part")
    for _ in range(3):
        try:
            r = requests.get(BUCKET + row.path.lstrip("/"), timeout=60)
            if r.status_code == 404:
                return "not at source"
            r.raise_for_status()
            part.write_bytes(r.content)
            part.replace(dest)
            return "ok"
        except requests.RequestException:
            time.sleep(3)
    return "failed"


if __name__ == "__main__":
    d = choose()
    print(d.groupby(["role", "label"]).size().to_string())
    with ThreadPoolExecutor(max_workers=3) as pool:
        d["status"] = list(pool.map(fetch, d.itertuples()))
    print(d["status"].value_counts().to_string())
    d[d["status"].isin(["ok", "cached"])].drop(columns="status").to_csv(PHOTOS, index=False)
