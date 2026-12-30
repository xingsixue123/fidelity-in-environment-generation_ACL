"""Deterministic solution validation; malformed submissions return False."""
import numpy as np


def _real(value, shape=None):
    a = np.asarray(value)
    if shape is not None and a.shape == (0,) and np.prod(shape) == 0:
        a = a.reshape(shape)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, float, np.integer, np.floating)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf" or (shape is not None and a.shape != shape):
        raise ValueError("Expected a real numeric array of the required shape")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite values")
    return a


def _ints(value, shape=None):
    if isinstance(value, (list, tuple)):
        if any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
            raise ValueError("Boolean indices are not integers")
    a = np.asarray(value)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, np.integer)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.int64)
    if a.size == 0:
        a = a.astype(np.int64)
    if a.dtype.kind not in "iu" or (shape is not None and a.shape != shape):
        raise ValueError("Expected integer indices of the required shape")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return False
    scale = max(1.0, float(np.max(np.abs(a), initial=0)), float(np.max(np.abs(b), initial=0)))
    return bool(np.linalg.norm(a / scale - b / scale) <=
                atol / scale + rtol * np.linalg.norm(b / scale))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except BaseException:
        return False


from sklearn.cluster import KMeans
from scipy.spatial.distance import cdist


def _check(problem, solution):
    X = _real(problem['X'])
    n, d = X.shape
    k = problem['k']
    labels = _ints(solution, (n,))
    if np.any(labels < 0) or np.any(labels >= k) or len(np.unique(labels)) != min(k, n):
        return False
    centers = np.vstack([X[labels == j].mean(axis=0) for j in range(k)])
    assigned = np.sum((X - centers[labels]) ** 2, axis=1)
    nearest = np.empty(n)
    for start in range(0, n, 1024):
        nearest[start:start+1024] = cdist(X[start:start+1024], centers, 'sqeuclidean').min(axis=1)
    # Allow the small stopping error of ordinary Lloyd implementations.
    if assigned.sum() > nearest.sum() + 1e-4 * max(1, assigned.sum()):
        return False
    baseline = KMeans(n_clusters=k, n_init=1, random_state=42).fit(X).inertia_
    return assigned.sum() <= 1.05 * baseline + 1e-8
