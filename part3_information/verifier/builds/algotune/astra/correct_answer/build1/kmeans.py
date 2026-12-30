"""Standalone solution validator for kmeans."""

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


def _indices(value, shape, upper):
    a = _real(value, shape)
    if np.any(a < 0) or np.any(a >= upper) or np.any(a != np.floor(a)):
        raise ValueError("invalid indices")
    return a.astype(np.int64)


from scipy.spatial.distance import cdist


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], float)
        n, d = X.shape
        k = int(problem["k"])
        labels = _indices(solution, (n,), k)
        counts = np.bincount(labels, minlength=k)
        # Repeated data can force fewer than k nonempty clusters.
        active = np.flatnonzero(counts)
        if len(active) != k and len(active) != len(np.unique(X, axis=0)):
            return False
        means = np.zeros((k, d))
        np.add.at(means, labels, X)
        means[active] /= counts[active, None]
        # Coincident means with positive inertia are unstable collapsed clusters,
        # even though a nearest-mean tie alone would disguise them as stationary.
        if len(active) > 1 and len(np.unique(X, axis=0)) >= k:
            separation = cdist(means[active], means[active], metric="sqeuclidean")
            np.fill_diagonal(separation, np.inf)
            if np.any(separation <= 1e-20):
                return False
        distances = cdist(X, means[active], metric="sqeuclidean")
        inverse = np.full(k, -1, dtype=int)
        inverse[active] = np.arange(len(active))
        assigned = distances[np.arange(n), inverse[labels]]
        best = distances.min(axis=1)
        # K-means is a local method in the task reference. Require a converged
        # Lloyd partition: its own means must induce its assignments, up to the
        # default stopping tolerance's small residual decrease in total inertia.
        excess = float(np.maximum(assigned-best, 0).sum())
        cost = float(assigned.sum())
        return bool(np.isfinite(cost) and excess <= 1e-4*cost + 1e-10)
    except Exception:
        return False
