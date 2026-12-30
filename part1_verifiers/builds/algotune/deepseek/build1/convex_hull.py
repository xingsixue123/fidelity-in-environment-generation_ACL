import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2 or len(pts) < 3 or not np.all(np.isfinite(pts)):
            return False
        if not isinstance(solution, dict):
            return False
        idx = np.asarray(solution["hull_vertices"])
        hpts = np.asarray(solution["hull_points"], dtype=float)
        if idx.ndim != 1 or hpts.ndim != 2 or hpts.shape != (idx.size, 2):
            return False
        if idx.size < 3 or np.any(idx != np.round(idx)):
            return False
        idx = idx.astype(int)
        if np.any((idx < 0) | (idx >= len(pts))) or len(np.unique(idx)) != idx.size:
            return False
        if not np.all(np.isfinite(hpts)):
            return False
        if not np.allclose(hpts, pts[idx], rtol=0.0, atol=1e-9):
            return False

        hull = ConvexHull(pts)
        expected = set(int(i) for i in hull.vertices)
        if set(int(i) for i in idx) != expected or idx.size != len(expected):
            return False

        scale = max(1.0, float(np.ptp(pts)))
        tol = 1e-10 * scale * scale
        p = hpts
        area2 = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1))
        if area2 <= tol:
            return False
        h = len(p)
        for i in range(h):
            a = p[i]
            b = p[(i + 1) % h]
            c = p[(i + 2) % h]
            cross = np.cross(b - a, c - b)
            if cross <= tol:
                return False
        for q in pts:
            for i in range(h):
                if np.cross(p[(i + 1) % h] - p[i], q - p[i]) < -1e-8 * scale * scale:
                    return False
        return True
    except Exception:
        return False
