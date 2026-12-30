"""Validator for the k-means clustering task."""
import numpy as np
from sklearn.cluster import KMeans as _SKLearnKMeans


def _inertia(X, labels, k):
    total = 0.0
    for j in range(k):
        pts = X[labels == j]
        if len(pts):
            total += float(np.sum((pts - np.mean(pts, axis=0)) ** 2))
    return total


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        if X.ndim != 2:
            return False
        n_samples = X.shape[0]
        k = int(problem["k"])
        if k <= 0:
            return False

        if isinstance(solution, dict):
            if "labels" not in solution:
                return False
            labels = np.asarray(solution["labels"])
        else:
            labels = np.asarray(solution)
        if labels.shape != (n_samples,):
            return False
        if not np.all(np.isfinite(labels)):
            return False
        if np.max(np.abs(labels - np.round(labels))) > 1e-9:
            return False
        labels = labels.astype(np.int64)
        if np.any(labels < 0) or np.any(labels >= k):
            return False

        n_used = len(np.unique(labels))
        if k <= n_samples:
            if n_used != k:
                return False
        elif n_used != n_samples:
            return False

        cost = _inertia(X, labels, k)

        ref_model = _SKLearnKMeans(n_clusters=k, n_init=1, random_state=0)
        ref_labels = np.asarray(ref_model.fit(X).labels_)
        ref_cost = _inertia(X, ref_labels, k)

        if cost > ref_cost * (1.0 + 1e-2) + 1e-9 * max(1.0, abs(ref_cost)):
            return False
        return True
    except Exception:
        return False
