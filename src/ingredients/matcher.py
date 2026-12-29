import csv
import re
from rapidfuzz import fuzz, process


def normalize(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9\s\-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_flags(path):
    index = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            names = [row["ingredient"]] + [a for a in row["aliases"].split(";") if a.strip()]
            for n in names:
                index[normalize(n)] = row
    return index


def parse_ingredients(text: str):
    text = re.sub(r"(?i)^\s*ingredients?\s*[:\-]?", "", text)
    parts = re.split(r"[,;\n•·]", text)
    return [normalize(p) for p in parts if normalize(p)]


def check(text: str, index: dict, cutoff: int = 90):
    keys = list(index.keys())
    hits = []
    for ing in parse_ingredients(text):
        if ing in index:
            row, score, how = index[ing], 100, "exact"
        elif len(ing) >= 6:
            m = process.extractOne(ing, keys, scorer=fuzz.ratio, score_cutoff=cutoff)
            if not m:
                continue
            row, score, how = index[m[0]], m[1], "fuzzy"
        else:
            continue
        hits.append({"found": ing, "flag": row["ingredient"], "tier": row["tier"],
                     "match": how, "score": round(score), "source": row["source_url"]})
    return hits