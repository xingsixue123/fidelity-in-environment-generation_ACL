"""Validator for convex_hull.

Accept iff hull_vertices is a list (or 1-D int array) of >= 3 distinct valid point indices,
hull_points equals points[hull_vertices] (to 1e-8 * max(1, |coord|)), the polygon built from the
exact input points is strictly convex and counter-clockwise (every turn is a strict left turn,
checked in exact rational arithmetic, so collinear vertices are rejected; total turning = 2*pi, i.e.
a simple polygon), and every input point lies inside or on the polygon (distance tolerance
1e-10 * max(1, max|coord|)). Any starting vertex is allowed.
"""
import math
from fractions import Fraction

import numpy as np

_PT_RTOL = 1e-8
_IN_TOL = 1e-10


def _int_list(obj):
    if obj is None or isinstance(obj, (str, bytes, dict)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.dtype.kind not in "iuf":
            return None
        obj = obj.tolist()
    try:
        seq = list(obj)
    except Exception:
        return None
    out = []
    for v in seq:
        if isinstance(v, (bool, np.bool_)):
            return None
        if isinstance(v, (int, np.integer)):
            out.append(int(v))
        elif isinstance(v, (float, np.floating)) and math.isfinite(float(v)) and float(v) == int(v):
            out.append(int(v))
        else:
            return None
    return out


def _numeric_array(obj):
    try:
        if obj is None or isinstance(obj, (str, bytes, dict)):
            return None
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.dtype.kind not in "iuf":
        return None
    return arr.astype(float)


def _contains_all(poly, q, tol):
    """poly: (h,2) CCW convex polygon; q: (k,2). True if every q is inside or within tol of it."""
    h = poly.shape[0]
    a = poly
    b = np.roll(poly, -1, axis=0)
    e = b - a
    elen = np.hypot(e[:, 0], e[:, 1])
    chunk = max(1, int(4_000_000 // max(1, h)))
    for s in range(0, q.shape[0], chunk):
        qq = q[s:s + chunk]
        cr = e[None, :, 0] * (qq[:, None, 1] - a[None, :, 1]) - e[None, :, 1] * (qq[:, None, 0] - a[None, :, 0])
        if np.any(cr < -tol * elen[None, :]):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2:
            return False
        N = pts.shape[0]
        if not isinstance(solution, dict):
            return False
        if "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        hv = _int_list(solution["hull_vertices"])
        if hv is None:
            return False
        h = len(hv)
        if h < 3:
            return False
        if any(v < 0 or v >= N for v in hv) or len(set(hv)) != h:
            return False
        hp = _numeric_array(solution["hull_points"])
        if hp is None or hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
            return False
        P = pts[hv]
        scale = max(1.0, float(np.max(np.abs(pts))))
        if np.any(np.abs(hp - P) > _PT_RTOL * np.maximum(1.0, np.abs(P))):
            return False

        # strict convexity + CCW, exact arithmetic
        F = [(Fraction(float(x)), Fraction(float(y))) for x, y in P]
        for i in range(h):
            ax, ay = F[i - 1]
            bx, by = F[i]
            cx, cy = F[(i + 1) % h]
            cr = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
            if cr <= 0:
                return False
        # simple polygon: total turning must be exactly one revolution
        e = np.roll(P, -1, axis=0) - P
        ang = np.arctan2(e[:, 1], e[:, 0])
        turn = np.mod(np.roll(ang, -1) - ang, 2 * np.pi)
        if abs(float(np.sum(turn)) - 2 * np.pi) > 1e-6:
            return False

        tol = _IN_TOL * scale
        # every input point inside / on the polygon. Check the extreme points first (cheap), then all.
        cand = None
        try:
            from scipy.spatial import ConvexHull
            cand = pts[ConvexHull(pts).vertices]
        except Exception:
            cand = None
        if cand is not None:
            # the polygon is convex, so containing the extreme points means containing all points
            return bool(_contains_all(P, cand, tol))
        return bool(_contains_all(P, pts, tol))
    except Exception:
        return False
