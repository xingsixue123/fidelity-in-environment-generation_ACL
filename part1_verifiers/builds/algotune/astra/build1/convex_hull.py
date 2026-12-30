"""Numerical solution validator; see DECISIONS.md for conventions."""
import numpy as np
from numbers import Real


def _real(value):
    a = np.asarray(value)
    if a.dtype.kind == "O":
        if not all(isinstance(x, Real) for x in a.flat):
            raise ValueError("non-numeric entry")
    elif a.dtype.kind not in "biuf":
        raise ValueError("expected real numbers")
    a = np.asarray(a, dtype=np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError("non-finite entry")
    return a


def _ints(value, low=None, high=None):
    if np.asarray(value).dtype.kind == "b":
        raise ValueError("boolean indices")
    a = _real(value)
    if not np.all(a == np.floor(a)):
        raise ValueError("non-integral index")
    if low is not None and np.any(a < low):
        raise ValueError("index too small")
    if high is not None and np.any(a >= high):
        raise ValueError("index too large")
    if np.any(np.abs(a) > 2**53 - 1):
        raise ValueError("index outside exact integer range")
    return a.astype(np.int64)


def _near(a, b, rtol=1e-6, atol=1e-8):
    # Shape equality prevents accidental NumPy broadcasting.
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return False
    scale = max(1., float(np.max(np.abs(b), initial=0.)))
    return bool(np.linalg.norm(a/scale - b/scale) <= atol/scale + rtol*np.linalg.norm(b/scale))

from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = _real(problem["points"])
        indices = _ints(solution["hull_vertices"], 0, len(points))
        reported = _real(solution["hull_points"])
        if indices.ndim != 1 or len(np.unique(indices)) != len(indices):
            return False
        if reported.shape != (len(indices), 2) or not _near(reported, points[indices], rtol=1e-7, atol=1e-8):
            return False
        unique = np.unique(points, axis=0)
        if len(unique) == 1:
            return len(indices) == 1 and bool(np.array_equal(points[indices[0]], unique[0]))
        if len(unique) == 2 or np.linalg.matrix_rank(unique - unique[0]) < 2:
            if len(indices) != 2:
                return False
            # Lexicographic endpoints are also the endpoints of a collinear set.
            return bool(np.array_equal(np.sort(points[indices], axis=0), np.sort(unique[[0,-1]], axis=0)))
        expected = points[ConvexHull(points).vertices]
        actual = points[indices]
        if actual.shape != expected.shape:
            return False
        # Cyclic shifts and different indices of identical points are valid.
        starts = np.flatnonzero(np.all(expected == actual[0], axis=1))
        return bool(any(np.array_equal(actual, np.roll(expected, -int(start), axis=0)) for start in starts))
    except Exception:
        return False
