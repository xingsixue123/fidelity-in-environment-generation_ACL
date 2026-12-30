"""Validator for the 2D convex hull task."""
import numpy as np
from scipy.spatial import ConvexHull


def _monotone_hull_indices(points):
    # Fallback strict convex hull (counter-clockwise, no collinear points).
    order = sorted(range(len(points)), key=lambda i: (points[i, 0], points[i, 1]))
    lower = []
    for idx in order:
        while len(lower) >= 2:
            a, b = lower[-2], lower[-1]
            cross = ((points[b, 0] - points[a, 0]) * (points[idx, 1] - points[a, 1])
                     - (points[b, 1] - points[a, 1]) * (points[idx, 0] - points[a, 0]))
            if cross <= 0:
                lower.pop()
            else:
                break
        lower.append(idx)
    upper = []
    for idx in reversed(order):
        while len(upper) >= 2:
            a, b = upper[-2], upper[-1]
            cross = ((points[b, 0] - points[a, 0]) * (points[idx, 1] - points[a, 1])
                     - (points[b, 1] - points[a, 1]) * (points[idx, 0] - points[a, 0]))
            if cross <= 0:
                upper.pop()
            else:
                break
        upper.append(idx)
    return lower[:-1] + upper[:-1]


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2:
            return False
        n = points.shape[0]
        if not isinstance(solution, dict):
            return False
        hv_raw = np.asarray(solution.get("hull_vertices"))
        hp = np.asarray(solution.get("hull_points"), dtype=float)
        if hv_raw.ndim != 1 or hp.ndim != 2 or hp.shape != (len(hv_raw), 2):
            return False
        if not np.all(np.isfinite(hv_raw)) or not np.all(np.isfinite(hp)):
            return False
        if np.max(np.abs(hv_raw - np.round(hv_raw))) > 1e-9:
            return False
        hv = hv_raw.astype(np.int64)
        if len(hv) != len(np.unique(hv)):
            return False
        if np.any(hv < 0) or np.any(hv >= n):
            return False
        if len(hv) > 1 and hv[0] == hv[-1]:
            return False
        if n < 3:
            return len(hv) == n

        # Returned coordinates must be exactly (numerically) the input coordinates.
        if np.max(np.abs(hp - points[hv])) > 1e-9 * max(1.0, float(np.max(np.abs(points)))):
            return False

        try:
            expected = set(int(v) for v in ConvexHull(points).vertices.tolist())
        except Exception:
            expected = set(int(v) for v in _monotone_hull_indices(points))
        if set(int(v) for v in hv.tolist()) != expected:
            return False

        # Strictly convex counter-clockwise polygon.
        m = len(hv)
        if m < 3:
            return False
        p = points[hv]
        cross = np.empty(m, dtype=float)
        for i in range(m):
            a = p[i]
            b = p[(i + 1) % m]
            c = p[(i + 2) % m]
            cross[i] = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        area = 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1)))
        if area <= 0:
            return False
        if np.any(cross < -1e-12 * max(1.0, float(np.max(np.abs(points))) ** 2)):
            return False
        return True
    except Exception:
        return False
