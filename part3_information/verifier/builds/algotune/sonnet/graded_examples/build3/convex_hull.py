import numpy as np
from fractions import Fraction

_TOL = 1e-9  # allowed distance by which a point may stick out of the claimed hull


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_))


def _orient_pos(ax, ay, bx, by, cx, cy):
    """Exact test: orientation of (a, b, c) strictly counter-clockwise (vectorised filter + exact fallback)."""
    detl = (bx - ax) * (cy - ay)
    detr = (by - ay) * (cx - ax)
    det = detl - detr
    err = 1e-15 * (np.abs(detl) + np.abs(detr))
    ok = det > err
    unsure = ~ok & (np.abs(det) <= err)
    if unsure.any():
        for idx in np.nonzero(unsure)[0]:
            A = [Fraction(float(v[idx])) for v in (ax, ay, bx, by, cx, cy)]
            d = (A[2] - A[0]) * (A[5] - A[1]) - (A[3] - A[1]) * (A[4] - A[0])
            if d > 0:
                ok[idx] = True
    return ok


def _degenerate_all_collinear(P):
    # exact check that all points lie on one line (used only for degenerate inputs)
    p0 = P[0]
    d = None
    for q in P[1:]:
        if q[0] != p0[0] or q[1] != p0[1]:
            d = (Fraction(float(q[0])) - Fraction(float(p0[0])), Fraction(float(q[1])) - Fraction(float(p0[1])))
            break
    if d is None:
        return True
    for q in P:
        c = d[0] * (Fraction(float(q[1])) - Fraction(float(p0[1]))) - d[1] * (Fraction(float(q[0])) - Fraction(float(p0[0])))
        if c != 0:
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2 or pts.shape[0] < 3 or not np.all(np.isfinite(pts)):
            return False
        N = pts.shape[0]
        if not isinstance(solution, dict):
            return False
        if "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        hv = solution["hull_vertices"]
        hp = solution["hull_points"]
        if isinstance(hv, (str, bytes, dict)) or isinstance(hp, (str, bytes, dict)):
            return False
        if isinstance(hv, np.ndarray):
            if hv.ndim != 1 or hv.dtype.kind not in "iu":
                return False
            idx = hv.astype(np.int64)
        else:
            hv = list(hv)
            if not all(_is_int(v) for v in hv):
                return False
            idx = np.array([int(v) for v in hv], dtype=np.int64)
        h = idx.size
        if h < 2:
            return False
        if idx.min() < 0 or idx.max() >= N:
            return False
        if np.unique(idx).size != h:
            return False
        try:
            hpa = np.asarray(hp, dtype=float)
        except Exception:
            return False
        if hpa.shape != (h, 2) or not np.all(np.isfinite(hpa)):
            return False
        P = pts[idx]
        if not np.allclose(hpa, P, rtol=1e-9, atol=1e-12):
            return False

        if h == 2:
            # only legitimate when every input point is collinear: hull = the two extreme points
            if not _degenerate_all_collinear(pts):
                return False
            order = np.lexsort((pts[:, 1], pts[:, 0]))
            ends = {int(order[0]), int(order[-1])}
            return {int(idx[0]), int(idx[1])} == ends or (
                np.allclose(np.sort(P, axis=0), np.sort(pts[[order[0], order[-1]]], axis=0)))
        if h < 3:
            return False

        # strictly convex, counter-clockwise: every consecutive triple turns strictly left
        a = P
        b = np.roll(P, -1, axis=0)
        c = np.roll(P, -2, axis=0)
        if not np.all(_orient_pos(a[:, 0], a[:, 1], b[:, 0], b[:, 1], c[:, 0], c[:, 1])):
            return False
        # simple polygon (not winding around several times): signed turning must total one revolution.
        # For a closed polygon with all left turns, being simple <=> the total turning angle is 2*pi.
        e = b - a
        e2 = np.roll(e, -1, axis=0)
        cr = e[:, 0] * e2[:, 1] - e[:, 1] * e2[:, 0]
        dt = e[:, 0] * e2[:, 0] + e[:, 1] * e2[:, 1]
        total = float(np.sum(np.arctan2(cr, dt)))
        if abs(total - 2 * np.pi) > 1e-6:
            return False

        # every input point inside (or on the boundary of) the polygon
        v0 = P[0]
        Q = pts - v0  # N x 2
        R = P - v0     # h x 2
        n1 = np.hypot(*R[1])
        nl = np.hypot(*R[h - 1])
        c1 = R[1, 0] * Q[:, 1] - R[1, 1] * Q[:, 0]
        cl = R[h - 1, 0] * Q[:, 1] - R[h - 1, 1] * Q[:, 0]
        if np.any(c1 < -_TOL * n1) or np.any(cl > _TOL * nl):
            return False
        lo = np.ones(N, dtype=np.int64)
        hi = np.full(N, h - 1, dtype=np.int64)
        for _ in range(int(h).bit_length() + 1):
            active = lo + 1 < hi
            if not active.any():
                break
            mid = (lo + hi) // 2
            ck = R[mid, 0] * Q[:, 1] - R[mid, 1] * Q[:, 0]
            cond = ck >= 0
            lo = np.where(active & cond, mid, lo)
            hi = np.where(active & ~cond, mid, hi)
        k = np.minimum(lo, h - 2)
        pk = P[k]
        pk1 = P[k + 1]
        ex = pk1[:, 0] - pk[:, 0]
        ey = pk1[:, 1] - pk[:, 1]
        cr2 = ex * (pts[:, 1] - pk[:, 1]) - ey * (pts[:, 0] - pk[:, 0])
        if np.any(cr2 < -_TOL * np.hypot(ex, ey)):
            return False
        return True
    except Exception:
        return False
