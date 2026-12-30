"""Standalone solution validator for convex_hull."""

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


def _close(a, b, rtol=1e-6, atol=1e-8):
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.shape == b.shape and np.all(np.isfinite(a)) and
                np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        raw = _real(solution["hull_vertices"])
        if raw.ndim != 1:
            return False
        vertices = _indices(raw, raw.shape, len(points))
        if len(vertices) < 3 or len(set(vertices.tolist())) != len(vertices):
            return False
        coords = _real(solution["hull_points"], (len(vertices), 2))
        if not _close(coords, points[vertices], rtol=1e-7, atol=1e-8):
            return False
        # Re-hull just the submitted points: rejects clockwise, stars and collinear extras.
        chosen = points[vertices]
        hull = ConvexHull(chosen)
        order = hull.vertices
        if len(order) != len(vertices):
            return False
        if not np.array_equal(np.roll(order, -int(np.argmin(order))), np.arange(len(order))):
            return False
        target = points[ConvexHull(points).vertices]
        if len(target) != len(chosen):
            return False
        # Start vertex is arbitrary; duplicate input coordinates may use either index.
        offsets = np.flatnonzero(np.all(target == chosen[0], axis=1))
        return any(np.array_equal(chosen, np.roll(target, -int(i), axis=0)) for i in offsets)
    except Exception:
        return False
