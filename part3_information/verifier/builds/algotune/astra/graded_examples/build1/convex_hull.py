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


from scipy.spatial import ConvexHull


def _check(problem, solution):
    P = _real(problem['points'])
    ids = _ints(solution['hull_vertices'])
    if ids.ndim != 1 or len(ids) < 3 or len(np.unique(ids)) != len(ids):
        return False
    if np.any(ids >= len(P)) or np.any(ids < 0):
        return False
    H = _real(solution['hull_points'], (len(ids), 2))
    if not np.allclose(H, P[ids], rtol=1e-9, atol=1e-10):
        return False
    E = P[ConvexHull(P).vertices]
    if H.shape != E.shape:
        return False
    # Any cyclic starting vertex; compare coordinates to permit duplicate input points.
    start = np.argmin(np.linalg.norm(E - P[ids[0]], axis=1))
    return np.allclose(P[ids], np.roll(E, -start, axis=0), rtol=1e-12, atol=1e-12)
