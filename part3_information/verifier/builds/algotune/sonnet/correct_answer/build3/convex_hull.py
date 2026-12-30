"""Validator for convex_hull.

The answer must be a strictly convex polygon (no collinear/repeated vertices, all turns to the left, i.e.
counter-clockwise, total turning 2*pi) whose vertices are input points (hull_vertices indices, with hull_points equal to
points[hull_vertices]) and which contains every input point.  A strictly convex polygon with input points as vertices
that contains all points is exactly the convex hull, so no further comparison is needed; completeness is verified
point-by-point (and, for very large inputs, via the polygon area against scipy's/Qhull's hull area)."""
import math
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem['points'], dtype=np.float64)
        if P.ndim != 2 or P.shape[1] != 2 or not np.all(np.isfinite(P)):
            return False
        N = P.shape[0]
        if not isinstance(solution, dict) or 'hull_vertices' not in solution or 'hull_points' not in solution:
            return False
        hv = np.asarray(solution['hull_vertices'])
        if hv.ndim != 1 or hv.dtype.kind not in 'iuf':
            return False
        if hv.dtype.kind == 'f':
            if not np.all(np.isfinite(hv)) or np.any(hv != np.round(hv)):
                return False
        hv = hv.astype(np.int64)
        h = len(hv)
        if h < 3:
            return False
        if hv.min() < 0 or hv.max() >= N or len(np.unique(hv)) != h:
            return False
        hp = np.asarray(solution['hull_points'], dtype=np.float64)
        if hp.shape != (h, 2) or not np.all(np.isfinite(hp)):
            return False
        V = P[hv]
        span = float(np.max(np.ptp(P, axis=0)))
        if span <= 0:
            return False
        if np.max(np.abs(hp - V)) > 1e-9 * max(span, float(np.max(np.abs(P)))):
            return False
        # strictly convex, counter-clockwise, simple polygon
        E = np.roll(V, -1, axis=0) - V           # edge i: V[i] -> V[i+1]
        E2 = np.roll(E, -1, axis=0)              # edge i+1
        cross = E[:, 0] * E2[:, 1] - E[:, 1] * E2[:, 0]
        dot = E[:, 0] * E2[:, 0] + E[:, 1] * E2[:, 1]
        ln = np.hypot(E[:, 0], E[:, 1]) * np.hypot(E2[:, 0], E2[:, 1])
        if np.any(ln <= 0):
            return False
        if np.any(cross <= 1e-12 * ln):
            return False
        turning = float(np.sum(np.arctan2(cross, dot)))
        if abs(turning - 2 * math.pi) > 1e-6:
            return False
        # all points inside / on the polygon
        elen = np.hypot(E[:, 0], E[:, 1])
        tol = 1e-9 * span
        if N * h <= 4_000_000:
            for s in range(0, N, max(1, 4_000_000 // h)):
                Q = P[s:s + max(1, 4_000_000 // h)]
                # signed distance of each point to each edge line (positive = left = inside)
                rx = Q[:, 0][:, None] - V[:, 0][None, :]
                ry = Q[:, 1][:, None] - V[:, 1][None, :]
                sd = (E[:, 0][None, :] * ry - E[:, 1][None, :] * rx) / elen[None, :]
                if np.min(sd) < -tol:
                    return False
        # area check against Qhull (also covers huge inputs)
        try:
            from scipy.spatial import ConvexHull
            ref_area = float(ConvexHull(P).volume)
            area = 0.5 * float(np.sum(V[:, 0] * np.roll(V[:, 1], -1) - np.roll(V[:, 0], -1) * V[:, 1]))
            if abs(area - ref_area) > 1e-9 * ref_area + 1e-15:
                return False
        except Exception:
            if N * h > 4_000_000:
                return False
        return True
    except Exception:
        return False
