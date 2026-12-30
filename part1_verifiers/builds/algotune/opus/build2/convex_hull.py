"""Validator for the convex_hull task (2-D).

Solution: {"hull_vertices": [indices], "hull_points": [[x, y], ...]}.  Accepted iff
  * hull_vertices are >= 3 distinct valid indices and hull_points[i] == points[hull_vertices[i]],
  * the polygon is strictly convex and counter-clockwise: every consecutive vertex triple makes a left
    turn and the polygon winds exactly once.  A vertex whose turn is exactly zero (checked exactly with
    rational arithmetic) is a 180-degree angle and is rejected, as the description demands; turns that
    are negative only within floating-point noise are tolerated,
  * every input point lies inside the polygon or on its boundary (within floating-point noise).
Together these imply the vertex set is exactly the set of extreme points (up to numerically ambiguous
near-collinear points).  Any starting vertex is accepted; the first vertex must not be repeated at the end.
"""
import math
import numbers
from fractions import Fraction

import numpy as np

EPS_REL = 1e-12        # orientation tolerance relative to (coordinate extent)^2
PT_RTOL = 1e-9         # hull_points must match points[hull_vertices]


def _as_int_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or np.any(a != np.round(a)):
            return None
        return a.astype(np.int64)
    if a.dtype.kind == "O":
        out = []
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                out.append(int(e))
            elif isinstance(e, (float, np.floating)) and float(e).is_integer():
                out.append(int(e))
            else:
                return None
        return np.asarray(out, dtype=np.int64).reshape(a.shape)
    return None


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _exact_cross(a, b, c):
    ax, ay = Fraction(float(a[0])), Fraction(float(a[1]))
    bx, by = Fraction(float(b[0])), Fraction(float(b[1]))
    cx, cy = Fraction(float(c[0])), Fraction(float(c[1]))
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _check(problem, solution):
    pts = np.asarray(problem["points"], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < 3 or not np.all(np.isfinite(pts)):
        return False
    n = pts.shape[0]
    if not isinstance(solution, dict) or "hull_vertices" not in solution or "hull_points" not in solution:
        return False
    hv = _as_int_array(solution["hull_vertices"])
    hp = _real_array(solution["hull_points"])
    if hv is None or hp is None or hv.ndim != 1:
        return False
    h = hv.shape[0]
    if h < 3 or hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
        return False
    if np.any(hv < 0) or np.any(hv >= n) or np.unique(hv).size != h:
        return False
    V = pts[hv]
    scale = float(np.max(np.abs(pts))) if n else 1.0
    extent = float(np.max(pts.max(axis=0) - pts.min(axis=0)))
    if extent <= 0:
        return False
    if np.any(np.abs(hp - V) > PT_RTOL * max(1.0, scale)):
        return False

    eps = EPS_REL * extent * extent

    # --- strict convexity, CCW orientation ---
    prev = np.roll(V, 1, axis=0)
    nxt = np.roll(V, -1, axis=0)
    e1 = V - prev
    e2 = nxt - V
    cross = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    if np.any(cross < -eps):
        return False
    # near-zero turns: decide exactly; an exactly collinear (180 degree) vertex is not allowed
    for i in np.nonzero(np.abs(cross) <= eps)[0]:
        if _exact_cross(prev[i], V[i], nxt[i]) == 0:
            return False
    # winding exactly once (total turning = 2*pi); rules out self-intersecting "star" polygons
    ang = np.arctan2(cross, np.einsum("ij,ij->i", e1, e2))
    if not abs(float(ang.sum()) - 2.0 * math.pi) < 1e-6:
        return False
    if np.any(np.einsum("ij,ij->i", e1, e1) == 0):
        return False

    # --- every point inside or on the boundary (O(n log h) wedge test) ---
    v0 = V[0]
    d1 = V[1] - v0
    rel = V[1:] - v0
    base = math.atan2(d1[1], d1[0])
    ang_v = np.arctan2(rel[:, 1], rel[:, 0]) - base
    ang_v = (ang_v + math.pi) % (2 * math.pi) - math.pi     # in [-pi, pi); first is 0
    if np.any(np.diff(ang_v) < -1e-12):
        return False
    qrel = pts - v0
    ang_q = np.arctan2(qrel[:, 1], qrel[:, 0]) - base
    ang_q = (ang_q + math.pi) % (2 * math.pi) - math.pi
    w = np.searchsorted(ang_v, ang_q, side="right") - 1     # wedge index into V[1:]
    w = np.clip(w, 0, h - 3)
    a = V[1 + w]
    b = V[2 + w]

    def side(a_, b_, q):  # cross((b-a), (q-a)) >= 0 means q is left of a->b
        return (b_[..., 0] - a_[..., 0]) * (q[:, 1] - a_[..., 1]) - (b_[..., 1] - a_[..., 1]) * (q[:, 0] - a_[..., 0])

    if np.any(side(a, b, pts) < -eps):
        return False
    first = np.broadcast_to(V[0], pts.shape)
    second = np.broadcast_to(V[1], pts.shape)
    last = np.broadcast_to(V[-1], pts.shape)
    if np.any(side(first, second, pts) < -eps):
        return False
    if np.any(side(last, first, pts) < -eps):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
