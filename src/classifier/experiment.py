"""Compare image models and training data on the same test photos.

python src/classifier/experiment.py resnet50 dinov3_s [--train extra_photo extra_case]
Every score is measured on the 978 core photos. Photos of one person's case, and near-identical
photos, always stay in the same fold. C is chosen inside the training folds only.
"""
import argparse
import os
import warnings

os.environ.setdefault("OMP_NUM_THREADS", "1")       # many small fits run faster on one thread

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, recall_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from data import DATA, choose
from embed import saved

C_GRID = (0.0003, 0.001, 0.003, 0.01, 0.03)


def features(names, photos):
    """Join the models' numbers side by side, each scaled to the same overall size."""
    parts = []
    for n in names.split("+"):
        x = saved(n)
        parts.append(np.stack([x[p] for p in photos]))
        parts[-1] = parts[-1] / np.linalg.norm(parts[-1], axis=1, keepdims=True)
    return np.hstack(parts)


def make_groups(d):
    """One number per set of photos that must not be split between training and testing."""
    x = saved("resnet50")
    _, case = np.unique(d["case_id"], return_inverse=True)
    have = np.array([p in x for p in d["photo"]])
    F = np.stack([x[p] for p in d["photo"][have]])
    F /= np.linalg.norm(F, axis=1, keepdims=True)
    n = case.max() + 1
    link = np.zeros((n, n), bool)
    i, j = np.where(F @ F.T > 0.92)
    link[case[have][i], case[have][j]] = True
    return connected_components(link)[1][case]


def fit(X, y, C):
    return make_pipeline(StandardScaler(), PCA(200, svd_solver="randomized", random_state=0),
                         LogisticRegression(max_iter=1000, tol=1e-3, class_weight="balanced", alpha=1 / C)).fit(X, y)


def best_c(X, y, groups):
    score = np.zeros(len(C_GRID))
    for tr, te in StratifiedGroupKFold(3, shuffle=True, random_state=0).split(X, y, groups):
        small = make_pipeline(StandardScaler(), PCA(200, svd_solver="randomized", random_state=0)).fit(X[tr])
        A, B = small.transform(X[tr]), small.transform(X[te])
        model = LogisticRegression(max_iter=1000, tol=1e-3, class_weight="balanced", warm_start=True)
        score += [balanced_accuracy_score(y[te], model.set_params(alpha=1 / C).fit(A, y[tr]).predict(B)) for C in C_GRID]
    return C_GRID[int(score.argmax())]


def out_of_fold(X, y, groups, core, seeds):
    """Probabilities for the core photos, one table per seed, from models that never saw their group."""
    classes, runs, chosen = np.unique(y), [], []
    for seed in range(seeds):
        P = np.zeros((len(y), len(classes)))
        for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=seed).split(X[core], y[core], groups[core]):
            te = np.flatnonzero(core)[te]
            train = ~np.isin(groups, groups[te])
            C = best_c(X[train], y[train], groups[train])
            chosen.append(C)
            P[te] = fit(X[train], y[train], C).predict_proba(X[te])
        runs.append(P[core])
    return classes, runs, chosen


def main():
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="+", help="names from embed.py; join with + to combine")
    ap.add_argument("--train", nargs="*", default=[], help="roles added to the training folds")
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    d = choose()
    for name in a.models:
        have = set.intersection(*(set(saved(n)) for n in name.split("+")))
        k = d[d["role"].isin(["core", *a.train]) & d["photo"].isin(have)].reset_index(drop=True)
        core = (k["role"] == "core").values
        y, X = k["label"].values, features(name, k["photo"])
        classes, runs, chosen = out_of_fold(X, y, make_groups(k), core, a.seeds)
        t, tone = y[core], k.loc[core, "tone2"].values
        preds = [classes[P.argmax(1)] for P in runs]
        by = {s: np.mean([balanced_accuracy_score(t[m], p[m]) for p in preds])
              for s, m in (("light", tone == "light (MST 1-3)"), ("dark", tone == "medium-dark (MST 4-10)"))}
        rec = np.mean([recall_score(t, p, average=None, labels=classes) for p in preds], axis=0)
        s = [balanced_accuracy_score(t, p) for p in preds]
        print(f"{name:22} train={len(k)} test={core.sum()} | balanced {np.mean(s):.3f} {np.round(s, 3).tolist()} | "
              f"light {by['light']:.3f} dark {by['dark']:.3f} | recall "
              + " ".join(f"{c[:6]} {r:.2f}" for c, r in zip(classes, rec)) + f" | C {pd.Series(chosen).mode()[0]}", flush=True)


if __name__ == "__main__":
    main()
