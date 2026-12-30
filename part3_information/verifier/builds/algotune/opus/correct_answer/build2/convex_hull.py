"""Validator for the convex_hull task (2-D).

Accepted: "hull_vertices" = distinct point indices forming the convex hull polygon in counter-clockwise order
(any starting vertex, first vertex not repeated) and "hull_points" = the coordinates of those points in the same
order. Checks:
  * hull_points[i] == points[hull_vertices[i]];
  * the polygon is counter-clockwise and strictly convex: every vertex is a strict left turn (an internal angle of
    exactly 180 degrees, i.e. a collinear boundary point, is rejected), with an exception only for vertices that
    Qhull itself reports as hull vertices (floating-point near-collinearity);
  * the polygon is simple (total turning = 2*pi);
  * every input point lies inside or on the polygon, up to a tiny distance tolerance (so every extreme point must
    be present).
"""
import numbers

import numpy as np
from scipy.spatial import ConvexHull

_DIST_TOL = 1e-9      # point-outside-polygon distance tolerance, relative to the extent of the point set
_COORD_TOL = 1e-9     # hull_points vs points[hull_vertices], relative to the extent of the point set
_TURN_TOL = 1e-9      # allowed sin(turn angle) deficit for Qhull vertices


def _as_index_list(x, n):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.ndim != 1:
        return None
    if a.dtype.kind in "iu":
        idx = a.astype(np.int64)
    elif a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        idx = a.astype(np.int64)
    elif a.dtype.kind == "O":
        out = []
        for e in a:
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Integral):
                return None
            out.append(int(e))
        idx = np.array(out, dtype=np.int64)
    else:
        return None
    if np.any(idx < 0) or np.any(idx >= n):
        return None
    return idx


def _as_real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "biuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _cross(ax, ay, bx, by):
    return ax * by - ay * bx


def _check(problem, solution):
    pts = np.asarray(problem["points"], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2:
        return False
    n = pts.shape[0]
    if not isinstance(solution, dict) or "hull_vertices" not in solution or "hull_points" not in solution:
        return False
    idx = _as_index_list(solution["hull_vertices"], n)
    if idx is None:
        return False
    h = idx.size
    if h < 3 or np.unique(idx).size != h:
        return False
    hp = _as_real_array(solution["hull_points"])
    if hp is None or hp.shape != (h, 2):
        return False

    extent = float(np.max(pts.max(axis=0) - pts.min(axis=0)))
    scale = max(extent, float(np.max(np.abs(pts))) * 1e-3, np.finfo(float).tiny)
    P = pts[idx]
    if np.max(np.abs(hp - P)) > _COORD_TOL * scale:
        return False

    # --- orientation, strict convexity, simplicity
    x, y = P[:, 0], P[:, 1]
    area2 = float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
    if not area2 > 0:
        return False                                   # clockwise or degenerate
    e = np.roll(P, -1, axis=0) - P                     # e[i] = P[i+1] - P[i]
    ein = np.roll(e, 1, axis=0)                        # edge entering vertex i
    cr = _cross(ein[:, 0], ein[:, 1], e[:, 0], e[:, 1])
    dt = ein[:, 0] * e[:, 0] + ein[:, 1] * e[:, 1]
    elen = np.hypot(e[:, 0], e[:, 1])
    if np.any(elen == 0):
        return False
    bad = ~(cr > 0)
    if np.any(bad):
        try:
            qh = set(ConvexHull(pts).vertices.tolist())
        except Exception:
            qh = set()
        sin_turn = cr / (np.roll(elen, 1) * elen)
        for i in np.nonzero(bad)[0]:
            if int(idx[i]) not in qh or sin_turn[i] < -_TURN_TOL:
                return False
    turning = float(np.sum(np.arctan2(cr, dt)))
    if abs(turning - 2.0 * np.pi) > 1e-6:
        return False                                   # self-overlapping (winds more than once)

    # --- containment of all points: O((n + h) log h) wedge search from P[0]
    tol = _DIST_TOL * scale
    P0 = P[0]
    D = P[1:] - P0                                     # rays to the other vertices, CCW-sorted, spanning < pi
    V = pts - P0
    c_first = _cross(D[0, 0], D[0, 1], V[:, 0], V[:, 1]) / np.hypot(D[0, 0], D[0, 1])
    c_last = _cross(D[-1, 0], D[-1, 1], V[:, 0], V[:, 1]) / np.hypot(D[-1, 0], D[-1, 1])
    if np.any(c_first < -tol) or np.any(c_last > tol):
        return False
    m = D.shape[0]                                     # = h - 1 >= 2
    # largest j in [0, m-2] with cross(D[j], v) >= 0  (sign is monotone in j inside the cone)
    lo = np.zeros(n, dtype=np.int64)
    hi = np.full(n, m - 2, dtype=np.int64)
    while True:
        active = lo < hi
        if not np.any(active):
            break
        mid = (lo + hi + 1) // 2
        c = _cross(D[mid, 0], D[mid, 1], V[:, 0], V[:, 1])
        go_up = active & (c >= 0)
        go_down = active & ~(c >= 0)
        lo = np.where(go_up, mid, lo)
        hi = np.where(go_down, mid - 1, hi)
    j = lo
    a = P[j + 1]
    b = P[j + 2]
    ab = b - a
    q = pts - a
    dist_out = -_cross(ab[:, 0], ab[:, 1], q[:, 0], q[:, 1]) / np.hypot(ab[:, 0], ab[:, 1])
    if np.any(dist_out > tol):
        return False
    return True
