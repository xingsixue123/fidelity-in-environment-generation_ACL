"""Validator for the convex_hull task.

A solution is accepted iff
  * it is a dict with "hull_vertices" (distinct valid integer indices, >= 3 of them) and "hull_points"
    (the coordinates of those indices, same order),
  * the vertex sequence is a counter-clockwise, simple, convex polygon (winding number +1) without exactly
    collinear (180 degree) vertices,
  * every input point lies inside or on the boundary of that polygon (tiny relative tolerance).
Because the vertices are input points, the last condition means the polygon is exactly the convex hull.
"""
import math

import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.complex128)
    if a.dtype.kind == "c":
        if a.size and not np.all(a.imag == 0):
            return None
        a = a.real
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _int_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.float64)
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)):
            return None
        return a.astype(np.int64)
    return None


def _check(problem, solution):
    pts = np.asarray(problem["points"], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < 3:
        return False
    n = pts.shape[0]
    if not isinstance(solution, dict):
        return False
    if "hull_vertices" not in solution or "hull_points" not in solution:
        return False

    idx = _int_array(solution["hull_vertices"])
    if idx is None or idx.ndim != 1:
        return False
    h = idx.shape[0]
    if h < 3 or h > n:
        return False
    if idx.min() < 0 or idx.max() >= n:
        return False
    if np.unique(idx).shape[0] != h:
        return False
    V = pts[idx]

    span = float(np.max(np.ptp(pts, axis=0)))
    if not (span > 0):
        return False
    mag = float(np.max(np.abs(pts)))

    # hull_points must be the coordinates of hull_vertices, in the same order
    hp = _real_array(solution["hull_points"])
    if hp is None or hp.shape != (h, 2):
        return False
    if not np.all(np.abs(hp - V) <= 1e-9 * max(mag, 1e-300) + 1e-12 * np.abs(V)):
        return False

    # ---- convexity / orientation / simplicity --------------------------------------------------
    e_next = np.roll(V, -1, axis=0) - V          # edge leaving vertex i
    e_prev = V - np.roll(V, 1, axis=0)           # edge entering vertex i
    len_next = np.hypot(e_next[:, 0], e_next[:, 1])
    len_prev = np.hypot(e_prev[:, 0], e_prev[:, 1])
    if np.any(len_next == 0):
        return False
    cross = e_prev[:, 0] * e_next[:, 1] - e_prev[:, 1] * e_next[:, 0]
    dot = e_prev[:, 0] * e_next[:, 0] + e_prev[:, 1] * e_next[:, 1]
    sin_turn = cross / (len_prev * len_next)
    # exactly collinear vertex (interior angle of exactly 180 degrees) is not a hull vertex
    if np.any(cross == 0.0):
        return False
    # clearly reflex vertex -> not convex (tiny tolerance for floating-point near-collinear points)
    if np.any(sin_turn < -1e-10):
        return False
    # total turning must be exactly one counter-clockwise revolution (rules out CW order and
    # self-overlapping star polygons)
    total_turn = float(np.sum(np.arctan2(cross, dot)))
    if abs(total_turn - 2.0 * math.pi) > 1e-6:
        return False
    area2 = float(np.sum(V[:, 0] * np.roll(V[:, 1], -1) - np.roll(V[:, 0], -1) * V[:, 1]))
    if not (area2 > 0):
        return False

    # ---- containment of every input point -------------------------------------------------------
    tol = 1e-9 * span  # allowed distance outside the polygon
    return _all_inside(V, pts, tol)


def _all_inside(V, P, tol):
    """Every point of P lies in the convex CCW polygon V (within distance tol)."""
    h = V.shape[0]
    v0 = V[0]
    dx = P[:, 0] - v0[0]
    dy = P[:, 1] - v0[1]

    def left_dist(a, b, px, py):
        ex = b[..., 0] - a[..., 0]
        ey = b[..., 1] - a[..., 1]
        c = ex * (py - a[..., 1]) - ey * (px - a[..., 0])
        return c / np.hypot(ex, ey)

    px = P[:, 0]
    py = P[:, 1]
    # edges adjacent to v0
    if np.any(left_dist(v0, V[1], px, py) < -tol):
        return False
    if np.any(left_dist(V[h - 1], v0, px, py) < -tol):
        return False
    if h == 3:
        return bool(np.all(left_dist(V[1], V[2], px, py) >= -tol))
    # binary search the fan wedge (v0, V[i], V[i+1]) containing each point, i in [1, h-2]
    m = P.shape[0]
    lo = np.ones(m, dtype=np.int64)
    hi = np.full(m, h - 1, dtype=np.int64)
    rel = V - v0
    while True:
        active = hi - lo > 1
        if not np.any(active):
            break
        mid = (lo + hi) // 2
        c = rel[mid, 0] * dy - rel[mid, 1] * dx
        go_right = (c >= 0) & active
        go_left = (~(c >= 0)) & active
        lo = np.where(go_right, mid, lo)
        hi = np.where(go_left, mid, hi)
    a = V[lo]
    b = V[lo + 1]
    d = left_dist(a, b, px, py)
    return bool(np.all(d >= -tol))
