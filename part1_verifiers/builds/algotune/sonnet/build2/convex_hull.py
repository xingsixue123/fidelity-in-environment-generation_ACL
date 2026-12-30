"""Validator for convex_hull.

The answer must be a list of distinct indices into `points`, in counter-clockwise order, such that
  * hull_points are exactly the coordinates of those points,
  * every vertex is a strict turn (no collinear / duplicate vertices, internal angle < 180 degrees),
  * every input point lies inside or on the boundary of the polygon.
Together these imply the polygon is the convex hull of the point set with a minimal vertex list.
"""
from fractions import Fraction

import numpy as np

_CONTAIN_TOL = 1e-12   # absolute distance by which a point may stick out of an edge (float noise)
_TURN_TOL = 1e-12      # relative (to edge lengths) reflex noise tolerated at a vertex
_EPS_BOUND = 3.3306690738754716e-16  # Shewchuk ccw error bound constant
_USE_FAST_PATH = True


def _int_vector(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.ndim != 1 or a.dtype == object or a.dtype.kind in "USVb":
        raise ValueError
    if a.dtype.kind == "f":
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)):
            raise ValueError
    elif a.dtype.kind not in "iu":
        raise ValueError
    return a.astype(np.int64)


def _exact_cross(a, b, c):
    ax, ay = Fraction(float(a[0])), Fraction(float(a[1]))
    bx, by = Fraction(float(b[0])), Fraction(float(b[1]))
    cx, cy = Fraction(float(c[0])), Fraction(float(c[1]))
    return (bx - ax) * (cy - by) - (by - ay) * (cx - bx)


def _is_cyclic_rotation(a, b):
    if len(a) != len(b):
        return False
    if len(a) == 0:
        return True
    idx = np.nonzero(b == a[0])[0]
    if idx.size != 1:
        return False
    return bool(np.array_equal(np.roll(b, -int(idx[0])), a))


def _check(problem, solution):
    pts = np.asarray(problem["points"], dtype=float)
    if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < 3 or not np.all(np.isfinite(pts)):
        return False
    N = pts.shape[0]
    if not isinstance(solution, dict) or "hull_vertices" not in solution or "hull_points" not in solution:
        return False
    hv = _int_vector(solution["hull_vertices"])
    h = hv.shape[0]
    if h < 3 or hv.min() < 0 or hv.max() >= N or np.unique(hv).shape[0] != h:
        return False
    hp_raw = solution["hull_points"]
    if isinstance(hp_raw, (str, bytes, dict)) or hp_raw is None:
        return False
    hp = np.asarray(hp_raw)
    if hp.dtype == object or hp.dtype.kind in "USV":
        return False
    hp = hp.astype(float)
    if hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
        return False
    A = pts[hv]
    if np.max(np.abs(hp - A)) > 1e-9:
        return False

    # ---- fast path: identical (up to rotation of the start) to the Qhull hull -------------------------------
    if _USE_FAST_PATH:
        try:
            from scipy.spatial import ConvexHull
            ref = np.asarray(ConvexHull(pts).vertices, dtype=np.int64)
            if _is_cyclic_rotation(hv, ref):
                return True
        except Exception:
            pass

    # ---- rigorous path ---------------------------------------------------------------------------------------
    B = np.roll(A, -1, axis=0)
    C = np.roll(A, -2, axis=0)
    e1 = B - A
    e2 = C - B
    t1 = e1[:, 0] * e2[:, 1]
    t2 = e1[:, 1] * e2[:, 0]
    cr = t1 - t2
    len1 = np.hypot(e1[:, 0], e1[:, 1])
    len2 = np.hypot(e2[:, 0], e2[:, 1])
    if np.any(len1 == 0):
        return False
    # reflex turns beyond float noise -> not convex / not counter-clockwise
    if np.any(cr < -_TURN_TOL * len1 * len2):
        return False
    # collinear (zero) turns are not allowed: exact test whenever the float value is within its error bound
    errb = _EPS_BOUND * (np.abs(t1) + np.abs(t2))
    for i in np.nonzero(np.abs(cr) <= errb)[0]:
        if _exact_cross(A[i], B[i], C[i]) == 0:
            return False
    # polygon must have positive orientation overall (guards against a clockwise polygon of tiny turns)
    area2 = float(np.sum(A[:, 0] * B[:, 1] - A[:, 1] * B[:, 0]))
    if not area2 > 0:
        return False

    # every point must be on the left of (or on) every directed edge
    ex = e1[:, 0]
    ey = e1[:, 1]
    tol = _CONTAIN_TOL * len1
    chunk = max(1, int(4_000_000 // max(h, 1)))
    for s in range(0, N, chunk):
        P = pts[s:s + chunk]
        # det[k, i] = cross(e_i, P_k - A_i)
        det = ex[None, :] * (P[:, 1:2] - A[None, :, 1]) - ey[None, :] * (P[:, 0:1] - A[None, :, 0])
        if np.any(det < -tol[None, :]):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
