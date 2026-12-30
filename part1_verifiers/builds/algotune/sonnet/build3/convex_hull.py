"""Validator for convex_hull.

Accepts a dict {'hull_vertices': [...], 'hull_points': [...]} iff
  * hull_vertices are distinct integer indices into problem['points'] (>= 3 of them) and hull_points equals
    points[hull_vertices] (to 1e-9);
  * the vertex sequence is a counter-clockwise, simple, *strictly* convex polygon (every turn is a left turn;
    collinear / 180-degree vertices are rejected, tiny float-noise reflex turns are tolerated);
  * every input point lies inside or on the boundary of the polygon (tolerance 1e-9 * bounding-box size).
A strictly convex polygon with vertices from the point set that contains the whole set is exactly the convex hull.
Any rotation of the starting vertex is fine.
"""
from fractions import Fraction
import numpy as np


def _exact_cross(a, b, c):
    ax, ay, bx, by, cx, cy = (Fraction(float(v)) for v in (*a, *b, *c))
    return (bx - ax) * (cy - by) - (by - ay) * (cx - bx)


def is_solution(problem, solution):
    try:
        pts = np.asarray(problem["points"], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < 3 or not np.all(np.isfinite(pts)):
            return False
        N = pts.shape[0]
        if not isinstance(solution, dict) or "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        hv = solution["hull_vertices"]
        if isinstance(hv, (str, bytes, dict)) or hv is None:
            return False
        hv = np.asarray(hv)
        if hv.ndim != 1 or hv.dtype.kind not in "iu" or hv.size < 3:
            return False
        hv = hv.astype(np.int64)
        if hv.min() < 0 or hv.max() >= N or len(np.unique(hv)) != len(hv):
            return False
        h = len(hv)
        V = pts[hv]
        hp = solution["hull_points"]
        if isinstance(hp, (str, bytes, dict)) or hp is None:
            return False
        hp = np.asarray(hp)
        if hp.dtype.kind not in "fiu" or hp.shape != (h, 2):
            return False
        hp = hp.astype(float)
        scale = float(max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1])))
        if scale <= 0:
            return False
        if not np.all(np.abs(hp - V) <= 1e-9 * max(scale, 1.0)):
            return False

        # ---- strict convexity, CCW, simple (total turning = 2*pi) ----
        prev = np.roll(V, 1, axis=0)
        nxt = np.roll(V, -1, axis=0)
        e1 = V - prev
        e2 = nxt - V
        cross = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        amb = 1e-13 * scale * scale
        for k in np.nonzero(cross <= amb)[0]:
            if cross[k] < -amb:
                return False
            ex = _exact_cross(prev[k], V[k], nxt[k])
            if ex == 0:
                return False  # collinear vertex: interior angle is 180 degrees
            if ex < 0 and float(-ex) > 1e-14 * scale * scale:
                return False
        ang = np.arctan2(cross, e1[:, 0] * e2[:, 0] + e1[:, 1] * e2[:, 1])
        if abs(float(ang.sum()) - 2 * np.pi) > 1e-6:
            return False
        area2 = float(np.sum(V[:, 0] * np.roll(V[:, 1], -1) - np.roll(V[:, 0], -1) * V[:, 1]))
        if area2 <= 0:
            return False

        # ---- every point inside or on the polygon ----
        tol = 1e-9 * scale
        c0 = V.mean(axis=0)
        th = np.arctan2(V[:, 1] - c0[1], V[:, 0] - c0[0])
        order = np.argsort(th)
        th_s = th[order]
        Vs = V[order]  # CCW order starting at smallest angle
        if np.any(np.diff(th_s) <= 0):
            return False
        phi = np.arctan2(pts[:, 1] - c0[1], pts[:, 0] - c0[0])
        k = np.searchsorted(th_s, phi, side="right") - 1  # wedge index, -1 means wrap-around
        k = np.mod(k, h)
        A = Vs
        B = np.roll(Vs, -1, axis=0)
        E = B - A
        L = np.hypot(E[:, 0], E[:, 1])
        for off in (-1, 0, 1):
            kk = (k + off) % h
            ex_ = E[kk]
            rel = pts - A[kk]
            cr = ex_[:, 0] * rel[:, 1] - ex_[:, 1] * rel[:, 0]
            if np.any(cr < -tol * L[kk]):
                return False
        return True
    except Exception:
        return False
