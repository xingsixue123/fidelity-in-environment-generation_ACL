"""Validator for the k-means clustering task."""
import numpy as np
from sklearn.cluster import KMeans


def _parse_labels(values, n, k):
    arr = np.asarray(values)
    if arr.shape != (n,):
        return None
    out = np.empty(n, dtype=np.int64)
    for i, v in enumerate(arr.reshape(-1)):
        if isinstance(v, (bool, np.bool_)):
            return None
        fv = float(v)
        if not np.isfinite(fv) or abs(fv - round(fv)) > 1e-9:
            return None
        iv = int(round(fv))
        if iv < 0 or iv >= k:
            return None
        out[i] = iv
    return out


def _sse(X, labels):
    total = 0.0
    for c in np.unique(labels):
        pts = X[labels == c]
        if len(pts) == 0:
            continue
        mean = pts.mean(axis=0)
        total += float(np.sum((pts - mean) ** 2))
    return total


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if X.ndim != 2 or k < 1:
            return False
        n = X.shape[0]
        labels = _parse_labels(solution, n, k)
        if labels is None:
            return False
        # The task asks for K disjoint clusters: every cluster must be used.
        if k <= n and len(np.unique(labels)) != k:
            return False

        user_cost = _sse(X, labels)

        # A genuine K-means answer is a fixed point of Lloyd's algorithm: each
        # point is assigned to its nearest centroid (the mean of its cluster).
        centroids = np.vstack([X[labels == c].mean(axis=0) for c in range(k)])
        dist2 = np.sum((X[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
        assigned = dist2[np.arange(n), labels]
        nearest = dist2.min(axis=1)
        if np.any(assigned > nearest + 1e-5 * np.maximum(1.0, nearest)):
            return False

        # Deterministic reference local optimum.  Any clustering with a
        # comparable cost is accepted; cluster labels are arbitrary.
        model = KMeans(n_clusters=k, n_init=1, random_state=0)
        model.fit(X)
        reference_cost = float(model.inertia_)
        # K-means has many local optima; accept legitimate converged solutions
        # even when they are somewhat worse than the best reference run.
        return user_cost <= reference_cost * 1.5 + 1e-6
    except Exception:
        return False
