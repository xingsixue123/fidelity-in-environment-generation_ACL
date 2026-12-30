"""Validator for the convex_hull task.

`hull_vertices` (distinct point indices) and `hull_points` (their coordinates, same order) must describe the convex
hull as a counter-clockwise, strictly convex polygon (any starting vertex, first vertex not repeated):
  * hull_points[i] == points[hull_vertices[i]] (to 1e-9 relative);
  * every turn is a left turn: a vertex whose cross product is clearly negative (beyond floating-point noise) is
    rejected, and so is a vertex whose three points are exactly collinear (an internal angle of exactly 180 degrees,
    forbidden by the description); numerically ambiguous near-collinear vertices are accepted either way;
  * the polygon winds exactly once (sum of exterior angles = 2 pi);
  * every input point lies inside or on the polygon (signed distance to each edge >= -1e-10 * coordinate scale).
Since all vertices are input points, these conditions force the vertex set to be the set of extreme points.
Degenerate input whose points are all collinear: the two extreme points are accepted.
"""
from fractions import Fraction

import numpy as np

EPS = np.finfo(np.float64).eps
CONTAIN_TOL = 1e-10
MATCH_RTOL = 1e-9


def _int_list(x):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    if isinstance(x, np.ndarray):
        if x.ndim != 1:
            return None
        if x.dtype.kind in "iu":
            return [int(v) for v in x.tolist()]
        if x.dtype.kind == "f" and np.all(np.isfinite(x)) and np.all(x == np.round(x)):
            return [int(v) for v in x.tolist()]
        if x.dtype != object:
            return None
        x = x.tolist()
    if not isinstance(x, (list, tuple)):
        return None
    out = []
    for v in list(x):
        if isinstance(v, (bool, np.bool_)):
            return None
        if isinstance(v, (int, np.integer)):
            out.append(int(v))
        elif isinstance(v, (float, np.floating)) and np.isfinite(v) and float(v) == int(v):
            out.append(int(v))
        else:
            return None
    return out


def _exact_cross(a, b, c):
    ax, ay = Fraction(float(a[0])), Fraction(float(a[1]))
    bx, by = Fraction(float(b[0])), Fraction(float(b[1]))
    cx, cy = Fraction(float(c[0])), Fraction(float(c[1]))
    return (bx - ax) * (cy - by) - (by - ay) * (cx - bx)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _collinear_case(pts, idx, scale):
    """All points collinear: accept exactly the two extreme points."""
    n = len(pts)
    if len(idx) != 2:
        return False
    d = pts - pts[0]
    far = int(np.argmax(np.einsum("ij,ij->i", d, d)))
    u = pts[far] - pts[0]
    L = float(np.hypot(u[0], u[1]))
    if L == 0.0:
        return False
    cr = np.abs(d[:, 0] * u[1] - d[:, 1] * u[0]) / L
    if np.max(cr) > CONTAIN_TOL * scale:
        return False  # not collinear: a genuine polygon is required
    t = d @ u
    lo, hi = int(np.argmin(t)), int(np.argmax(t))
    return set(idx) == {lo, hi} and n >= 2


def _check(problem, solution):
    pts = np.asarray(problem["points"], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 2 or not np.all(np.isfinite(pts)):
        return False
    n = pts.shape[0]
    if not isinstance(solution, dict) or "hull_vertices" not in solution or "hull_points" not in solution:
        return False
    idx = _int_list(solution["hull_vertices"])
    if idx is None:
        return False
    h = len(idx)
    if len(set(idx)) != h or any(i < 0 or i >= n for i in idx):
        return False
    hp_raw = solution["hull_points"]
    if hp_raw is None or isinstance(hp_raw, (str, bytes, dict, set)):
        return False
    hp = np.asarray(hp_raw, dtype=np.float64)
    if h == 0 or hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
        return False
    V = pts[np.asarray(idx, dtype=np.int64)]
    scale = max(1.0, float(np.max(np.abs(pts))))
    if np.any(np.abs(hp - V) > MATCH_RTOL * scale):
        return False
    if h < 3:
        return _collinear_case(pts, idx, scale)

    # --- strict convexity, counter-clockwise ---------------------------------------------------------------
    prev = np.roll(V, 1, axis=0)
    nxt = np.roll(V, -1, axis=0)
    e1 = V - prev
    e2 = nxt - V
    cross = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    l1 = np.hypot(e1[:, 0], e1[:, 1])
    l2 = np.hypot(e2[:, 0], e2[:, 1])
    if np.any(l1 == 0.0):
        return False
    tau = 16.0 * EPS * scale * (l1 + l2) + 1e-12 * l1 * l2
    if np.any(cross < -tau):
        return False
    for i in np.nonzero(np.abs(cross) <= tau)[0]:
        if _exact_cross(prev[i], V[i], nxt[i]) == 0:
            return False  # exactly collinear vertex (180 degree angle)
    dot = e1[:, 0] * e2[:, 0] + e1[:, 1] * e2[:, 1]
    turning = float(np.sum(np.arctan2(cross, dot)))
    if abs(turning - 2.0 * np.pi) > 1e-6:
        return False

    # --- containment of every input point (fan from V[0], binary search on angle) -------------------------
    v0 = V[0]
    w = V[1:] - v0                      # h-1 vectors, CCW angular order within < pi
    w1 = w[0]
    ang = np.arctan2(w1[0] * w[:, 1] - w1[1] * w[:, 0], w1[0] * w[:, 0] + w1[1] * w[:, 1])
    if np.any(np.diff(ang) < -1e-12):
        return False
    rel = pts - v0
    ang_p = np.arctan2(w1[0] * rel[:, 1] - w1[1] * rel[:, 0], w1[0] * rel[:, 0] + w1[1] * rel[:, 1])
    t = np.searchsorted(ang, ang_p, side="right")  # wedge between V[t] and V[t+1] (V index), roughly
    t = np.clip(t, 1, h - 2)
    edge_len = np.hypot(e2[:, 0], e2[:, 1])     # edge i: V[i] -> V[i+1]
    tol = CONTAIN_TOL * scale

    def left_dist(ei):
        a = V[ei]
        d = e2[ei]
        return (d[..., 0] * (pts[:, 1] - a[..., 1]) - d[..., 1] * (pts[:, 0] - a[..., 0])) / edge_len[ei]

    for ei in (np.full(n, 0), np.full(n, h - 1), t - 1, t, np.minimum(t + 1, h - 1)):
        if np.any(left_dist(ei) < -tol):
            return False
    return True
