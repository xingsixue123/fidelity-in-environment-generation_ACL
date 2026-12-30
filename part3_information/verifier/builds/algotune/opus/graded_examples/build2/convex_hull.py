"""Validator for convex_hull.

Checks: hull_vertices are distinct valid point indices (>= 3), hull_points equal points[hull_vertices] (up to
1e-12 relative), the polygon is counter-clockwise and strictly convex (every turn is a strict left turn, collinear
vertices are not allowed; near-zero turns are decided in exact rational arithmetic), it winds exactly once, and
every input point lies inside or on it (tolerance 1e-10 * coordinate scale).
"""
import math
from fractions import Fraction

import numpy as np

_PT_RTOL = 1e-12
_IN_TOL = 1e-10


def _int_indices(x):
    if x is None or isinstance(x, (str, bytes, dict)):
        return None
    a = np.asarray(x)
    if a.ndim != 1 or a.dtype == object:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _exact_cross(o, a, b):
    ox, oy = Fraction(float(o[0])), Fraction(float(o[1]))
    ax, ay = Fraction(float(a[0])), Fraction(float(a[1]))
    bx, by = Fraction(float(b[0])), Fraction(float(b[1]))
    return (ax - ox) * (by - oy) - (ay - oy) * (bx - ox)


def _check(problem, solution):
    if not isinstance(solution, dict):
        return False
    if "hull_vertices" not in solution or "hull_points" not in solution:
        return False
    pts = np.asarray(problem["points"], dtype=float)
    if pts.ndim != 2 or pts.shape[1] != 2:
        return False
    N = pts.shape[0]

    hv = _int_indices(solution["hull_vertices"])
    if hv is None:
        return False
    h = hv.size
    if h < 3 or h > N:
        return False
    if np.any(hv < 0) or np.any(hv >= N):
        return False
    if np.unique(hv).size != h:
        return False

    hp_raw = solution["hull_points"]
    if hp_raw is None or isinstance(hp_raw, (str, bytes, dict)):
        return False
    hp = np.asarray(hp_raw)
    if hp.dtype == object or hp.dtype.kind not in "iuf":
        return False
    hp = hp.astype(float)
    if hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
        return False
    V = pts[hv]
    scale = max(1.0, float(np.max(np.abs(pts))))
    if np.any(np.abs(hp - V) > _PT_RTOL * scale):
        return False

    # strict convexity + counter-clockwise orientation
    P = V
    Pn = np.roll(P, -1, axis=0)
    Pp = np.roll(P, 1, axis=0)
    e1 = P - Pp
    e2 = Pn - P
    cr = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    mag = np.abs(e1[:, 0] * e2[:, 1]) + np.abs(e1[:, 1] * e2[:, 0])
    amb = np.abs(cr) <= 1e-12 * mag + 1e-300
    if np.any(cr[~amb] <= 0):
        return False
    for i in np.nonzero(amb)[0]:
        if _exact_cross(Pp[i], P[i], Pn[i]) <= 0:
            return False
    # winding exactly once (total turning 2*pi)
    dot = e1[:, 0] * e2[:, 0] + e1[:, 1] * e2[:, 1]
    turning = float(np.sum(np.arctan2(cr, dot)))
    if abs(turning - 2 * math.pi) > 1e-6:
        return False
    area2 = float(np.sum(P[:, 0] * Pn[:, 1] - Pn[:, 0] * P[:, 1]))
    if not area2 > 0:
        return False

    # every point inside or on the polygon (fan from vertex 0, vectorised wedge search)
    v0 = P[0]
    d1 = P[1] - v0
    R = P[1:] - v0
    ang = np.arctan2(d1[0] * R[:, 1] - d1[1] * R[:, 0], d1[0] * R[:, 0] + d1[1] * R[:, 1])
    ang[0] = 0.0
    if np.any(np.diff(ang) <= 0) or ang[-1] >= math.pi:
        # a strictly convex CCW polygon has strictly increasing fan angles below pi
        return False
    Q = pts - v0
    angq = np.arctan2(d1[0] * Q[:, 1] - d1[1] * Q[:, 0], d1[0] * Q[:, 0] + d1[1] * Q[:, 1])
    k = np.searchsorted(ang, angq, side="right") - 1
    w = np.clip(k, 0, h - 3)          # fan triangle (v0, P[w+1], P[w+2]); outer edge index w+1
    E = Pn - P                         # edge i goes P[i] -> P[i+1]
    elen = np.sqrt(np.sum(E * E, axis=1))
    if np.any(elen == 0):
        return False
    tol = _IN_TOL * scale
    cand = [w, w + 1, w + 2, np.zeros_like(w), np.full_like(w, h - 1)]
    for e in cand:
        e = np.mod(e, h)
        a = P[e]
        ev = E[e]
        rel = pts - a
        dist = (ev[:, 0] * rel[:, 1] - ev[:, 1] * rel[:, 0]) / elen[e]
        if np.any(dist < -tol):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
