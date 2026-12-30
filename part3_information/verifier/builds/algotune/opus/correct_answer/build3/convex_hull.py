"""Validator for the convex_hull task.

hull_vertices: distinct point indices forming a strictly convex polygon listed in
counter-clockwise order (any starting vertex, first vertex not repeated); hull_points
must equal points[hull_vertices].  Checks:
  * every consecutive triple makes a strict left turn (exact orientation predicate, so
    exactly collinear points on hull edges are rejected: interior angle must be < 180
    degrees), and the polygon winds exactly once (simple, not a star polygon);
  * every input point lies inside or on the polygon (tolerance ~1e-9 of the point-set
    diameter, to absorb rounding in hull codes that drop barely-extreme points).
Since the vertices are input points and the polygon contains all points, the polygon
is the convex hull.
"""
from fractions import Fraction

import numpy as np


def _int_array_1d(x):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.ndim != 1:
        return None
    if a0.size == 0:
        return None
    if a0.dtype.kind in "iu":
        return a0.astype(np.int64)
    if a0.dtype.kind == "f":
        if not np.all(np.isfinite(a0)) or not np.all(a0 == np.round(a0)):
            return None
        return a0.astype(np.int64)
    if a0.dtype.kind == "O":
        out = []
        for v in a0.tolist():
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)):
                return None
            out.append(int(v))
        return np.array(out, dtype=np.int64)
    return None


def _orient_sign(ax, ay, bx, by, cx, cy):
    """Exact sign of cross(b - a, c - a) for float inputs (vectorised with float filter)."""
    t1 = (bx - ax) * (cy - ay)
    t2 = (by - ay) * (cx - ax)
    det = t1 - t2
    errbound = 4.0 * np.finfo(np.float64).eps * (np.abs(t1) + np.abs(t2))
    sign = np.sign(det)
    unsure = ~(np.abs(det) > errbound)
    if np.any(unsure):
        for i in np.flatnonzero(unsure):
            fax, fay = Fraction(float(ax[i])), Fraction(float(ay[i]))
            d = ((Fraction(float(bx[i])) - fax) * (Fraction(float(cy[i])) - fay)
                 - (Fraction(float(by[i])) - fay) * (Fraction(float(cx[i])) - fax))
            sign[i] = (d > 0) - (d < 0)
    return sign


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    if P.ndim != 2 or P.shape[1] != 2 or P.shape[0] < 3:
        return False
    n = P.shape[0]
    if not isinstance(solution, dict):
        return False
    if "hull_vertices" not in solution or "hull_points" not in solution:
        return False
    hv = _int_array_1d(solution["hull_vertices"])
    if hv is None:
        return False
    h = hv.size
    if h < 3 or np.any(hv < 0) or np.any(hv >= n):
        return False
    if np.unique(hv).size != h:
        return False
    hp0 = np.asarray(solution["hull_points"])
    if hp0.dtype.kind not in "iuf":
        return False
    hp = np.array(hp0, dtype=np.float64)
    V = P[hv]
    if hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
        return False
    span = float(np.max(P.max(axis=0) - P.min(axis=0)))
    scale = max(span, float(np.max(np.abs(P))), 1e-300)
    if np.max(np.abs(hp - V)) > 1e-12 * scale:
        return False

    # Strict left turn at every vertex (exact predicate).
    A = V
    B = np.roll(V, -1, axis=0)
    C = np.roll(V, -2, axis=0)
    s = _orient_sign(A[:, 0], A[:, 1], B[:, 0], B[:, 1], C[:, 0], C[:, 1])
    if not np.all(s > 0):
        return False
    # Winds exactly once: exterior angles sum to 2*pi.
    e1 = B - A
    e2 = C - B
    cr = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    dt = e1[:, 0] * e2[:, 0] + e1[:, 1] * e2[:, 1]
    total = float(np.sum(np.arctan2(cr, dt)))
    if abs(total - 2.0 * np.pi) > 1e-6:
        return False

    # Containment of every point: locate each point's wedge around an interior point,
    # then test against that edge and its two neighbours.
    c = V.mean(axis=0)
    ang = np.arctan2(V[:, 1] - c[1], V[:, 0] - c[0])
    k0 = int(np.argmin(ang))
    order = (np.arange(h) + k0) % h
    angs = ang[order]
    if np.any(np.diff(angs) <= 0):
        return False
    Vo = V[order]
    Vn = np.roll(Vo, -1, axis=0)
    edge = Vn - Vo
    elen = np.sqrt(np.sum(edge * edge, axis=1))
    if np.any(elen <= 0):
        return False
    tol = 1e-9 * scale
    phi = np.arctan2(P[:, 1] - c[1], P[:, 0] - c[0])
    idx = np.searchsorted(angs, phi, side="right") - 1
    idx[idx < 0] = h - 1
    for off in (-1, 0, 1):
        j = (idx + off) % h
        d = (edge[j, 0] * (P[:, 1] - Vo[j, 1]) - edge[j, 1] * (P[:, 0] - Vo[j, 0])) / elen[j]
        if np.any(d < -tol):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
