"""Train, test and save the concern classifier.

python src/classifier/data.py                                                     # choose and download photos
python src/classifier/embed.py dinov3_s dinov3_b --roles core extra_photo extra_case other # turn them into numbers
python src/classifier/train.py                                                    # writes models/classifier.joblib

It learns from cases in the proportions SCIN has them, including conditions the app cannot name, so its
confidence is meant to be the real chance of being right. Results go to results/classifier_*.csv.
"""
import os
import warnings
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("OMP_NUM_THREADS", "1")

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.sparse.csgraph import connected_components  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from classifier import BACKBONE, MODEL_PATH, NAMED, ROOT, decide, join, unit  # noqa: E402
from data import choose  # noqa: E402
from embed import saved  # noqa: E402

THRESHOLD = 0.5         # name a condition only when it is more likely than not; fixed before testing
SAME_PHOTO = 0.95       # similarity above which two photos are treated as copies
C_GRID = (0.0001, 0.0003, 0.001, 0.003, 0.01, 0.03)
NEIGHBOURS = 5
REPEATS = 3
MIN_NAMED = 30          # with fewer test photos than this, a condition gets the overall rate instead of its own


def make_groups(X, case_ids):
    """Photos of one case, and near-identical photos, must not be split between training and testing."""
    _, case = np.unique(case_ids, return_inverse=True)
    link = np.zeros((case.max() + 1,) * 2, bool)
    i, j = np.where(X @ X.T > SAME_PHOTO)
    link[case[i], case[j]] = True
    return connected_components(link)[1][case]


def prepare(X):
    return make_pipeline(StandardScaler(), PCA(200, svd_solver="randomized", random_state=0)).fit(X)


def regression(C):
    return LogisticRegression(max_iter=1000, tol=1e-3, alpha=1 / C)


def pick_c(F, y, w, groups):
    """The C that gives the most honest probabilities (lowest log loss) inside the training photos."""
    loss = np.zeros(len(C_GRID))
    for tr, te in StratifiedGroupKFold(3, shuffle=True, random_state=0).split(F, y, groups):
        for i, C in enumerate(C_GRID):
            m = regression(C).fit(F[tr], y[tr], sample_weight=w[tr])
            p = m.predict_proba(F[te])[np.arange(len(te)), np.searchsorted(m.classes_, y[te])]
            loss[i] -= np.average(np.log(p), weights=w[te])
    return C_GRID[int(loss.argmin())]


def fit(X, y, w, groups):
    pre = prepare(X)
    F = pre.transform(X)
    C = pick_c(F, y, w, groups)
    return make_pipeline(*[s for _, s in pre.steps], regression(C).fit(F, y, sample_weight=w)), C


def interval(right, cases, n=1000):
    """95% interval for a share, resampling whole cases."""
    if not len(right):
        return None, None
    totals = pd.DataFrame({"c": cases, "r": right}).groupby("c")["r"].agg(["sum", "size"]).values
    pick = np.random.default_rng(0).integers(len(totals), size=(n, len(totals)))
    s = totals[pick].sum(axis=1)
    return np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5]).round(3)


def summary(r, group):
    named = r[r["answer"].isin(NAMED)]
    known = r[r["label"].isin(NAMED)]
    low, high = interval(named["right"].values, named["case"].values)
    return dict(group=group, photos=r["photo"].nunique(), named=round(len(named) / len(r), 3),
                right_when_named=round(named["right"].mean(), 3), low=low, high=high,
                known_found=round(known["right"].mean(), 3),
                others_named=round(r.loc[r["label"] == "other", "answer"].isin(NAMED).mean(), 3))


def main():
    warnings.filterwarnings("ignore")
    each = [saved(name) for name in BACKBONE.split("+")]
    d = choose()
    d = d[d["photo"].isin(set.intersection(*map(set, each)))].reset_index(drop=True)
    rows = [np.stack([x[p] for p in d["photo"]]) for x in each]
    X, y = join(rows), d["label"].values.astype(str)
    w = (1 / d.groupby("case_id")["photo"].transform("size")).values        # each case counts once
    groups = make_groups(unit(rows[0]), d["case_id"])       # SAME_PHOTO was chosen for the first model
    print(d.groupby(["role", "label"]).size().to_string(), "\ncases:", d["case_id"].nunique(), "groups:", len(set(groups)),
          "largest:", np.bincount(groups).max(), "photos")

    # one photo per case is tested, as in the app, and only by models that never saw that person's photos
    test = np.flatnonzero(d["role"] != "extra_photo")

    def fold(job):
        seed, te = job
        train = ~np.isin(groups, groups[te])
        model, C = fit(X[train], y[train], w[train], groups[train])
        return pd.DataFrame(dict(seed=seed, photo=d["photo"].values[te], case=groups[te], tone=d["tone2"].values[te],
                                 label=y[te], top=model.classes_[0], **dict(zip(model.classes_, model.predict_proba(X[te]).T)))), C

    jobs = [(seed, test[te]) for seed in range(REPEATS) for _, te in
            StratifiedGroupKFold(5, shuffle=True, random_state=seed).split(X[test], y[test], groups[test])]
    with ThreadPoolExecutor(max_workers=3) as pool:
        parts = list(pool.map(fold, jobs))
    print("C chosen:", [c for _, c in parts])
    r = pd.concat([p for p, _ in parts], ignore_index=True)
    r["top"] = r[list(NAMED)].idxmax(axis=1)
    r["confidence"] = r[list(NAMED)].max(axis=1)
    r["answer"] = [decide(t, c, 1, THRESHOLD, 0) for t, c in zip(r["top"], r["confidence"])]
    r["right"] = r["answer"] == r["label"]

    rows = [summary(r, "all"), *(summary(g, t) for t, g in r.groupby("tone"))]
    rows += [summary(r[r["answer"] == c], f"answer: {c}") for c in NAMED]
    table = pd.DataFrame(rows)
    table.loc[table["group"].str.startswith("answer"), ["named", "known_found", "others_named"]] = None
    print(table.to_string(index=False))
    table.to_csv(ROOT / "results" / "classifier_unsure.csv", index=False)

    r["said"] = pd.cut(r["confidence"], [0, .1, .2, .3, .4, .5, .6, .7, 1])
    honest = r.assign(hit=r["top"] == r["label"]).groupby("said", observed=True).agg(
        photos=("hit", lambda h: round(len(h) / REPEATS)), confidence=("confidence", "mean"), right=("hit", "mean")).round(3)
    print(honest.to_string())
    honest.to_csv(ROOT / "results" / "classifier_calibration.csv")

    singles = X[test].astype(np.float32)
    sim = singles @ singles.T
    np.fill_diagonal(sim, 0)
    near = np.sort(sim, axis=1)[:, -NEIGHBOURS:].mean(axis=1)
    model, C = fit(X, y, w, groups)
    named = r[r["answer"].isin(NAMED)]
    rates = {c: float((g if g["photo"].nunique() >= MIN_NAMED else named)["right"].mean())
             for c in NAMED for g in [named[named["answer"] == c]]}
    print("rates shown in the app:", rates, "| what wrong answers really were:",
          named.loc[~named["right"], "label"].value_counts(normalize=True).round(2).to_dict())
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({"backbone": BACKBONE, "model": model, "reference": singles.astype(np.float16), "neighbours": NEIGHBOURS,
                 "threshold": THRESHOLD, "min_similarity": float(np.percentile(near, 1)),
                 "right_rate": rates}, MODEL_PATH)
    print("saved", MODEL_PATH, "| C", C, "| min similarity", round(float(np.percentile(near, 1)), 3))


if __name__ == "__main__":
    main()
