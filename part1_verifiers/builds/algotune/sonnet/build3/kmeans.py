"""Validator for kmeans.

solution = list/array of n_samples integer labels in [0, k). k-means is non-convex, so "correct" is defined by quality:
  * labels are integers in [0, k), one per sample, and ALL k clusters are non-empty;
  * the within-cluster sum of squares of the labelling (centroids = cluster means, i.e. the cost in the task text)
    is <= 1.10 * best_known, where best_known is the best inertia of 3 deterministic k-means++ runs of sklearn
    (random_state=0). 10% is larger than the spread of normal converged runs for k >= 6 (max observed ~7%), but far
    below the cost of random / degenerate / unconverged labellings (typically 1.4x - 4x). For k <= 5 an unlucky
    single sklearn run (the reference itself is unseeded) can land in a worse local optimum and be rejected.
"""
import numpy as np

_CACHE = {}


def _baseline(X, k):
    from sklearn.cluster import KMeans

    key = (X.shape, k, hash(X.tobytes()))
    if key in _CACHE:
        return _CACHE[key]
    best = np.inf
    km = KMeans(n_clusters=k, n_init=3, random_state=0).fit(X)
    best = float(km.inertia_)
    if len(_CACHE) > 32:
        _CACHE.clear()
    _CACHE[key] = best
    return best


def is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = problem["k"]
        if isinstance(k, (bool, np.bool_)) or int(k) != k:
            return False
        k = int(k)
        if X.ndim != 2 or X.shape[0] < k or k < 1 or not np.all(np.isfinite(X)):
            return False
        n, d = X.shape
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        lab = np.asarray(solution)
        if lab.ndim != 1 or lab.shape[0] != n or lab.dtype.kind not in "iu":
            return False
        lab = lab.astype(np.int64)
        if lab.min() < 0 or lab.max() >= k:
            return False
        counts = np.bincount(lab, minlength=k)
        if np.any(counts == 0):
            return False
        means = np.empty((k, d))
        for j in range(d):
            means[:, j] = np.bincount(lab, weights=X[:, j], minlength=k) / counts
        cost = float(np.sum((X - means[lab]) ** 2))
        base = _baseline(X, k)
        return bool(cost <= base * 1.10 + 1e-9)
    except Exception:
        return False
