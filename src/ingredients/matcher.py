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


def extract_block(text):
    t = re.sub(r"\s+", " ", text)
    m = re.search(r"(?i)ingredients?\s*[:\-]?\s*(.*?)(?=\b(cautions?|warnings?|directions?|storage)\b|$)", t)
    return m.group(1).strip() if m else t


def items_from(text):
    out = []
    for part in re.split(r"[,;•·]", extract_block(text)):
        part = part.strip()
        if not part:
            continue
        out.append(normalize(part))
        out += [normalize(x) for x in re.findall(r"\(([^)]+)\)", part)]
        out.append(normalize(re.sub(r"\([^)]*\)", " ", part)))
    return [i for i in dict.fromkeys(out) if i]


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


def check_substring(text, index, partial_cutoff=90, min_fuzzy_len=8):
    blob = normalize(text)
    hits = []
    for key, row in index.items():
        if len(key) < min_fuzzy_len:
            # short names must match as whole words, so "quinol" can't fire inside "quinoline"
            ok = re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", blob) is not None
            score = 100 if ok else 0
        else:
            score = fuzz.partial_ratio(key, blob)
            ok = score >= partial_cutoff
        if ok:
            hits.append({"found": key, "flag": row["ingredient"], "tier": row["tier"],
                         "match": "substring", "score": round(score), "source": row["source_url"]})
    return hits


def check_all(text, index):
    seen, out = set(), []
    for h in check(text, index) + check_substring(text, index):
        if h["flag"] not in seen:
            seen.add(h["flag"])
            out.append(h)
    return out