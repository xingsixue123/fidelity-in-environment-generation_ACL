"""Validator for convex_hull.

Accepted iff hull_vertices are distinct valid point indices forming a strictly convex counter-clockwise polygon
(no 180-degree vertices, decided with exact rational arithmetic), hull_points are exactly those points in the same
order, and every input point lies inside or on that polygon (checked against the true extreme points from qhull).
"""
from fractions import Fraction

import numpy as np

_PTS_RTOL = 1e-12     # hull_points must be copies of the input coordinates


def _int_list(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    if isinstance(x, np.ndarray):
        if x.ndim != 1 or x.dtype.kind not in "iu":
            return None
        return [int(v) for v in x.tolist()]
    if not isinstance(x, (list, tuple)):
        return None
    out = []
    for v in x:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
            return None
        out.append(int(v))
    return out


def _exact_cross(o, a, b):
    ox, oy = Fraction(float(o[0])), Fraction(float(o[1]))
    return (Fraction(float(a[0])) - ox) * (Fraction(float(b[1])) - oy) - \
           (Fraction(float(a[1])) - oy) * (Fraction(float(b[0])) - ox)


def _signs(O, A, B):
    """Exact sign of cross(A-O, B-O) for arrays of 2D points (float filter + exact fallback)."""
    ax, ay = A[:, 0] - O[:, 0], A[:, 1] - O[:, 1]
    bx, by = B[:, 0] - O[:, 0], B[:, 1] - O[:, 1]
    cr = ax * by - ay * bx
    bound = 1e-12 * (np.abs(ax * by) + np.abs(ay * bx) + 1e-300)
    sign = np.sign(cr)
    unsure = np.nonzero(np.abs(cr) <= bound)[0]
    for i in unsure:
        c = _exact_cross(O[i], A[i], B[i])
        sign[i] = (c > 0) - (c < 0)
    return sign


def _check(problem, solution):
    pts = np.asarray(problem["points"], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2:
        return False
    n = pts.shape[0]
    if not isinstance(solution, dict) or "hull_vertices" not in solution or "hull_points" not in solution:
        return False

    hv = _int_list(solution["hull_vertices"])
    if hv is None:
        return False
    h = len(hv)
    if h < 3 or len(set(hv)) != h or min(hv) < 0 or max(hv) >= n:
        return False

    hp = solution["hull_points"]
    if isinstance(hp, (str, bytes, dict)) or hp is None:
        return False
    hp = np.asarray(hp)
    if hp.dtype == object or hp.dtype.kind not in "iuf" or hp.shape != (h, 2):
        return False
    hp = hp.astype(np.float64)
    V = pts[hv]
    if not np.all(np.isfinite(hp)) or not np.all(np.abs(hp - V) <= _PTS_RTOL * np.maximum(1.0, np.abs(V))):
        return False

    # strictly convex, counter-clockwise: every turn is a strict left turn
    prev = np.roll(V, 1, axis=0)
    nxt = np.roll(V, -1, axis=0)
    if not np.all(_signs(prev, V, nxt) > 0):
        return False
    # a polygon whose turns are all left turns may still wind around more than once: total turning must be 2*pi
    e = nxt - V
    ang = np.arctan2(e[:, 1], e[:, 0])
    turn = np.diff(np.concatenate([ang, ang[:1]]))
    turn = (turn + np.pi) % (2 * np.pi) - np.pi
    if abs(turn.sum() - 2 * np.pi) > 1e-6:
        return False

    # containment: all extreme points of the input must be inside or on the polygon
    try:
        from scipy.spatial import ConvexHull
        cand = np.unique(ConvexHull(pts).vertices)
    except Exception:
        cand = np.arange(n)
    C = pts[cand]
    hv_set = set(hv)
    B = nxt
    chunk = max(1, int(2_000_000 // max(1, h)))
    for s in range(0, len(C), chunk):
        P = C[s:s + chunk]
        # cross(B - A, P - A) for every (point, edge)
        ex = (B[:, 0] - V[:, 0])[None, :]
        ey = (B[:, 1] - V[:, 1])[None, :]
        px = P[:, 0:1] - V[None, :, 0]
        py = P[:, 1:2] - V[None, :, 1]
        cr = ex * py - ey * px
        bound = 1e-12 * (np.abs(ex * py) + np.abs(ey * px) + 1e-300)
        if np.any(cr < -bound):
            return False
        ii, jj = np.nonzero(np.abs(cr) <= bound)
        for i, j in zip(ii, jj):
            gi = int(cand[s + i])
            if gi in hv_set:
                continue
            if _exact_cross(V[j], B[j], P[i]) < 0:
                return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
