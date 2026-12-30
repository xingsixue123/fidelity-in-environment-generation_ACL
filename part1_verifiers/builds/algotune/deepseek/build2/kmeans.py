import math

import numpy as np
from sklearn.cluster import KMeans


def _labels(value, n, k):
    arr = np.asarray(value)
    if arr.ndim != 1 or arr.shape[0] != n or arr.dtype.kind not in "iuf":
        return None
    af = arr.astype(float)
    if not np.all(np.isfinite(af)):
        return None
    labels = np.rint(af).astype(np.int64)
    if not np.allclose(af, labels, rtol=0.0, atol=1e-8):
        return None
    if np.any(labels < 0) or np.any(labels >= k):
        return None
    return labels


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if X.ndim != 2 or len(X) == 0 or k < 1 or not np.all(np.isfinite(X)):
            return False
        labels = _labels(solution, len(X), k)
        if labels is None:
            return False
        if len(np.unique(labels)) != k:
            return False

        centroids = np.vstack([X[labels == j].mean(axis=0) for j in range(k)])
        diff = X[:, None, :] - centroids[None, :, :]
        d2 = np.sum(diff * diff, axis=2)
        own = d2[np.arange(len(X)), labels]
        nearest = np.min(d2, axis=1)
        local_tol = 1e-8 * max(1.0, float(np.max(d2)))
        if np.any(own > nearest + local_tol):
            return False

        cost = float(np.sum(own))
        reference = KMeans(n_clusters=k, n_init=3, random_state=0).fit(X)
        reference_cost = float(reference.inertia_)
        if not math.isfinite(reference_cost):
            return False
        return cost <= reference_cost * 1.10 + 1e-7 * max(1.0, reference_cost)
    except Exception:
        return False
