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

from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        p = _array(problem["points"])
        idx = _indices(solution["hull_vertices"])
        if idx.ndim != 1 or len(idx) < 3 or len(np.unique(idx)) != len(idx):
            return False
        if np.any(idx < 0) or np.any(idx >= len(p)):
            return False
        coords = _array(solution["hull_points"], (len(idx), 2))
        if not _close(coords, p[idx], rtol=1e-7, atol=1e-9):
            return False
        expected = p[ConvexHull(p).vertices]
        chosen = p[idx]
        if chosen.shape != expected.shape:
            return False
        # Coordinate comparison also permits another index of a duplicate point.
        starts = np.flatnonzero(np.all(expected == chosen[0], axis=1))
        return bool(any(np.array_equal(chosen, np.roll(expected, -int(s), axis=0)) for s in starts))
    except Exception:
        return False
