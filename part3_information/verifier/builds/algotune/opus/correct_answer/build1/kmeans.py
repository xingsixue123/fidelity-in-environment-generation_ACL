"""Validator for the kmeans task.

The answer is a list of n integer labels in [0, k).  K-means is NP-hard and the reference (scikit-learn KMeans) is a
randomised local-search heuristic, so "correct" means "a k-means clustering of reference quality".  With
cost = within-cluster sum of squares of the labelling (centroids = cluster means) and base = cost of a
deterministic strong baseline (scikit-learn KMeans, k-means++, n_init=4, random_state=0), the answer is accepted if
  (A) cost <= 1.2 * base, or
  (B) the labelling is a genuine k-means local optimum - exactly min(k, n) non-empty clusters and every point is
      (up to 1e-9 relative) closest to the mean of its own cluster (a Lloyd fixed point, which is what scikit-learn
      returns) - and cost <= 2.5 * base.
(B) accepts the occasional poor local optimum of a single k-means++ run (seen up to 2.2x base for k = 3);
random / constant / early-stopped labellings fail both (random labels are >= 1.4x base and never fixed points).
"""
import math

import numpy as np

RATIO = 1.2
LOCAL_OPT_RATIO = 2.5


def _is_lloyd_fixed_point(X, labels, k, kk):
    counts = np.bincount(labels, minlength=k)
    if int(np.count_nonzero(counts)) != kk:
        return False
    used = np.nonzero(counts)[0]
    centers = np.zeros((k, X.shape[1]))
    np.add.at(centers, labels, X)
    centers[used] /= counts[used, None]
    C = centers[used]
    x2 = np.einsum("ij,ij->i", X, X)
    c2 = np.einsum("ij,ij->i", C, C)
    D = np.maximum(x2[:, None] + c2[None, :] - 2.0 * (X @ C.T), 0.0)
    pos = np.searchsorted(used, labels)
    own = D[np.arange(X.shape[0]), pos]
    scale = x2 + float(np.max(c2))
    return bool(np.all(own <= D.min(axis=1) * (1.0 + 1e-9) + 1e-12 * scale))


def _labels(sol, n):
    if sol is None or isinstance(sol, (str, bytes, dict, set)):
        return None
    if isinstance(sol, np.ndarray):
        if sol.ndim != 1:
            return None
        if sol.dtype.kind in "iu":
            return sol.astype(np.int64)
        if sol.dtype.kind == "f":
            if not np.all(np.isfinite(sol)) or not np.all(sol == np.round(sol)):
                return None
            return sol.astype(np.int64)
        if sol.dtype != object:
            return None
        sol = sol.tolist()
    if not isinstance(sol, (list, tuple)):
        return None
    vals = list(sol)
    out = np.empty(len(vals), dtype=np.int64)
    for i, v in enumerate(vals):
        if isinstance(v, (bool, np.bool_)):
            return None
        if isinstance(v, (int, np.integer)):
            out[i] = int(v)
        elif isinstance(v, (float, np.floating)) and math.isfinite(float(v)) and float(v) == int(v):
            out[i] = int(v)
        else:
            return None
    return out


def _cost(X, labels, k):
    counts = np.bincount(labels, minlength=k).astype(np.float64)
    sums = np.zeros((k, X.shape[1]))
    np.add.at(sums, labels, X)
    nz = counts > 0
    centers = np.zeros_like(sums)
    centers[nz] = sums[nz] / counts[nz, None]
    diff = X - centers[labels]
    return float(np.einsum("ij,ij->", diff, diff))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = problem["k"]
    if isinstance(k, bool) or X.ndim != 2:
        return False
    k = int(k)
    n = X.shape[0]
    lab = _labels(solution, n)
    if lab is None or lab.shape != (n,):
        return False
    if n == 0:
        return True
    if np.any(lab < 0) or np.any(lab >= k):
        return False
    cost = _cost(X, lab, k)

    import warnings
    from sklearn.cluster import KMeans
    kk = min(k, n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        km = KMeans(n_clusters=kk, n_init=4, random_state=0).fit(X)
    base = _cost(X, np.asarray(km.labels_, dtype=np.int64), k)
    slack = 1e-9 * max(1.0, base)
    if cost <= RATIO * base + slack:
        return True
    if cost > LOCAL_OPT_RATIO * base + slack:
        return False
    return _is_lloyd_fixed_point(X, lab, k, kk)
