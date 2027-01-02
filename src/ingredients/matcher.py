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
        hits.append({"found": ing, "flag": row["ingredient"], "tier": row["tier"], "reason": row["reason"],
                     "match": how, "score": round(score), "source": row["source_url"]})
    return hits


# characters OCR often confuses; applied to both the flag names and the label text
LOOKALIKES = str.maketrans({"1": "l", "i": "l", "0": "o", "5": "s"})


def fold(s: str) -> str:
    return normalize(s).translate(LOOKALIKES)


def strip_free_claims(text, index):
    """Remove claims like "hydroquinone-free" or "contains no mercury".

    Only the claim is removed, so the same name in the ingredient list still flags.
    Unclear wording is left in: a false alarm is safer than a missed ingredient.
    """
    names = sorted(index, key=len, reverse=True)
    name = "(?:" + "|".join(re.escape(n).replace(r"\ ", r"\s+") for n in names) + ")"
    several = rf"{name}(?:\s*(?:and|or|&|/)\s*{name})*"
    before = rf"\b(?:free\s+(?:from|of)|without|no)\s+{several}(?![a-z0-9])"
    after = rf"(?<![a-z0-9]){name}(?:-\s?free\b|[ \t]+free\b(?=\s*(?:[.,;:!\n]|$)))"
    return re.sub(rf"(?i){before}|{after}", " , ", text)


# ordinary ingredients whose names contain a flagged name: the antioxidant TBHQ is not hydroquinone
HARMLESS = re.compile(r"(?i)\bt(?:ert)?(?:iary)?[\s.-]*butyl[\s-]*hydroquinone\b")
# too close to an ordinary name (glycyrrhetinic acid) to accept misspellings inside longer text
EXACT_ONLY = {"retinoic acid"}


def check_substring(text, index, partial_cutoff=90, min_fuzzy_len=8):
    # search the text as printed, and again with words split by a line-end hyphen rejoined
    rejoined = re.sub(r"(?<=[A-Za-z])-\s+(?=[A-Za-z])", "", text)
    blob = fold(text + " , " + rejoined)
    scores = {}
    for key in index:
        folded = fold(key)
        # "quinol" must be a whole word, so it can't fire inside "quinoline"; names of 7+ letters
        # (mercury, calomel) may be joined to a neighbour, as in "aquacalomel"
        if (folded in blob if len(key) >= 7 else
                re.search(rf"(?<![a-z0-9]){re.escape(folded)}(?![a-z0-9])", blob)):
            scores[key] = 100
    # names already found are taken out before looking for misspelt ones, so that
    # "clobetasone" is not also reported as a misspelling of "clobetasol"
    rest = blob
    for key in sorted(scores, key=len, reverse=True):
        rest = rest.replace(fold(key), " ")
    for key in index:
        if key not in scores and key not in EXACT_ONLY and len(key) >= min_fuzzy_len:
            score = fuzz.partial_ratio(fold(key), rest)
            if score >= partial_cutoff:
                scores[key] = score
    return [{"found": key, "flag": row["ingredient"], "tier": row["tier"], "reason": row["reason"],
             "match": "substring", "score": round(scores[key]), "source": row["source_url"]}
            for key, row in index.items() if key in scores]


def check_all(text, index):
    text = HARMLESS.sub(" , ", strip_free_claims(text, index))
    seen, out = set(), []
    for h in check(text, index) + check_substring(text, index):
        if h["flag"] not in seen:
            seen.add(h["flag"])
            out.append(h)
    return out


def load_vocab(path):
    """Words of 4+ letters from a list of common ingredient names, one name per line."""
    with open(path, encoding="utf-8") as f:
        return sorted({w for line in f for w in fold(line).split() if len(w) >= 4})


def readability(text, vocab, word_cutoff=85):
    """Share of longer words in the ingredient block that look like known ingredient words."""
    words = [w for w in fold(extract_block(text)).split() if len(w) >= 4]
    known = sum(process.extractOne(w, vocab, scorer=fuzz.ratio, score_cutoff=word_cutoff) is not None
                for w in words)
    return (known / len(words) if words else 0.0), len(words)


# written by vlm_reader.py wherever part of the label could not be read
UNREADABLE_MARK = re.compile(r"\[\s*unreadable\s*\]", re.IGNORECASE)


def scan_label(text, index, vocab, min_readability=0.6, min_words=5):
    """Check a label, and say so when the text is too garbled to trust an empty result."""
    has_gap = UNREADABLE_MARK.search(text) is not None
    text = UNREADABLE_MARK.sub(" , ", text)
    hits = check_all(text, index)
    score, n_words = readability(text, vocab)
    if hits:
        status = "flagged"          # always report a match, even on a badly read label
    elif has_gap or n_words < min_words or score < min_readability:
        status = "unreadable"       # ask for a new photo; never treat this as "no flags"
    else:
        status = "no_flags_found"
    return {"status": status, "readability": round(score, 2), "hits": hits}
