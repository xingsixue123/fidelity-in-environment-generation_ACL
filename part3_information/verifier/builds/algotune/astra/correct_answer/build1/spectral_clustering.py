"""Standalone solution validator for spectral_clustering."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


from sklearn.cluster import SpectralClustering


def _cut(affinity, labels, k):
    degree = affinity.sum(axis=1)
    value = 0.0
    for c in range(k):
        inside = labels == c
        volume = degree[inside].sum()
        if volume > 0:
            value += affinity[np.ix_(inside, ~inside)].sum() / volume
    return float(value)


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["similarity_matrix"], float)
        n, k = len(A), int(problem["n_clusters"])
        labels = _real(solution["labels"], (n,))
        if np.any(labels != np.floor(labels)):
            return False
        if "n_clusters" in solution:
            count = _real(solution["n_clusters"], ())
            if count != k:
                return False
        # Names of clusters have no semantic meaning.
        _, labels = np.unique(labels, return_inverse=True)
        if len(np.unique(labels)) != min(k, n):
            return False
        if k >= n or k == 1:
            return True
        reference = SpectralClustering(n_clusters=k, affinity="precomputed",
                                       assign_labels="kmeans", random_state=42).fit_predict(A)
        W = A.copy()
        np.fill_diagonal(W, 0)
        achieved, baseline = _cut(W, labels, k), _cut(W, reference, k)
        # No true_labels are returned by the actual generator. Compare graph
        # partition quality rather than requiring the reference's exact labels.
        return bool(np.isfinite(achieved) and achieved <= baseline*1.01 + 1e-8)
    except Exception:
        return False
