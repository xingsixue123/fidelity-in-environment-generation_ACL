"""Validator for kmeans.

Solution: a sequence of n integer labels in [0, k).  Its cost is the within-cluster sum of squares with each
centroid the mean of the points assigned to it.  k-means is NP-hard and the reference is a single randomly
initialised sklearn KMeans run, so the solution is accepted if its cost is within 5% of a deterministic reference
run (sklearn KMeans(n_clusters=k, n_init=1, random_state=0)):  0.95 * cost_sol <= cost_ref + 1e-5.
"""
import numpy as np

_SLACK = 0.95
_ABS_TOL = 1e-5


def _labels(sol, n, k):
    if sol is None or isinstance(sol, (str, bytes, dict, set)):
        return None
    a = np.asarray(sol)
    if a.dtype == object or a.ndim != 1 or a.shape[0] != n:
        return None
    if a.dtype.kind in "iu":
        a = a.astype(np.int64)
    elif a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        a = a.astype(np.int64)
    else:
        return None
    if n and (a.min() < 0 or a.max() >= k):
        return None
    return a


def _cost(X, labels, k):
    counts = np.bincount(labels, minlength=k).astype(float)
    sums = np.zeros((k, X.shape[1]))
    np.add.at(sums, labels, X)
    nz = counts > 0
    cent = np.zeros_like(sums)
    cent[nz] = sums[nz] / counts[nz, None]
    diff = X - cent[labels]
    return float(np.sum(diff * diff))


def _reference_cost(X, k):
    from sklearn.cluster import KMeans
    km = KMeans(n_clusters=k, n_init=1, random_state=0).fit(X)
    return _cost(X, np.asarray(km.labels_, dtype=np.int64), k)


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=float)
    k = int(problem["k"])
    if X.ndim != 2 or k < 1:
        return False
    n = X.shape[0]
    lab = _labels(solution, n, k)
    if lab is None:
        return False
    if n == 0:
        return True
    cost = _cost(X, lab, k)
    if not np.isfinite(cost):
        return False
    if k >= n:
        ref = 0.0 if np.unique(X, axis=0).shape[0] <= k else _reference_cost(X, k)
    else:
        ref = _reference_cost(X, k)
    return _SLACK * cost <= ref + _ABS_TOL


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
