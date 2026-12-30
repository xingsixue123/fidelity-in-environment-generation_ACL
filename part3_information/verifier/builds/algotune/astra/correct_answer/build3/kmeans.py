"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np


def _array(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, (int, float, np.integer, np.floating, np.bool_)) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        raise ValueError("boolean indices")
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
        raise ValueError("boolean indices")
    if raw.dtype.kind == "O" and any(isinstance(x, (bool, np.bool_)) for x in raw.flat):
        raise ValueError("boolean indices")
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError("non-integral index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-7):
    return bool(a.shape == b.shape and np.all(np.isfinite(a))
                and np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from scipy.spatial.distance import cdist


def is_solution(problem, solution) -> bool:
    try:
        x = _array(problem["X"])
        n, d = x.shape
        k = int(problem["k"])
        labels = _indices(solution, (n,))
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        counts = np.bincount(labels, minlength=k)
        if np.any(counts == 0):
            return False
        centers = np.zeros((k, d))
        np.add.at(centers, labels, x)
        centers /= counts[:, None]
        distances = cdist(x, centers, metric="sqeuclidean")
        assigned = distances[np.arange(n), labels]
        inertia = assigned.sum()
        # sklearn's stopping rule can leave tiny assignment inconsistencies.
        if np.sum(assigned - distances.min(axis=1)) > 1e-8 + 1e-4 * inertia:
            return False
        # Coincident centers are not a local minimum if an unused distinct data
        # location could split them and strictly reduce the objective.
        if len(np.unique(centers, axis=0)) < min(k, len(np.unique(x, axis=0))):
            return False
        return bool(np.isfinite(inertia))
    except Exception:
        return False
