"""Validator for kmeans.

Accept iff the answer is a length-n sequence of integer labels in [0, k) whose within-cluster sum
of squares (each cluster scored around its own mean) satisfies 0.95 * cost <= ref_cost + 1e-5, where
ref_cost is the cost of a deterministic run of the reference algorithm
(sklearn KMeans(n_clusters=k, random_state=0)). k-means is NP-hard and the reference itself is a
single local optimum, so a ~5% slack over the reference is the acceptance band.
"""
import numpy as np

_FACTOR = 0.95
_TOL = 1e-5


def _labels(obj, n):
    if obj is None or isinstance(obj, (str, bytes, dict)):
        return None
    try:
        a = np.asarray(obj)
    except Exception:
        return None
    if a.shape != (n,):
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _cost(X, lab, k):
    counts = np.bincount(lab, minlength=k).astype(float)
    sums = np.zeros((k, X.shape[1]))
    np.add.at(sums, lab, X)
    nz = counts > 0
    cent = np.zeros_like(sums)
    cent[nz] = sums[nz] / counts[nz, None]
    diff = X - cent[lab]
    return float(np.einsum("ij,ij->", diff, diff))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if X.ndim != 2 or k < 1:
            return False
        n = X.shape[0]
        lab = _labels(solution, n)
        if lab is None:
            return False
        if n == 0:
            return True
        if np.any(lab < 0) or np.any(lab >= k):
            return False
        cost = _cost(X, lab, k)
        if k >= n:
            ref_cost = 0.0
        else:
            from sklearn.cluster import KMeans

            km = KMeans(n_clusters=k, random_state=0).fit(X)
            ref_cost = _cost(X, np.asarray(km.labels_, dtype=np.int64), k)
        return bool(_FACTOR * cost <= ref_cost + _TOL)
    except Exception:
        return False
