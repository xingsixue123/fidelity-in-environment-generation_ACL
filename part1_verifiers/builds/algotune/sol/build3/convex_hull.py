import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        raw = np.asarray(solution['hull_vertices'])
        if raw.ndim != 1 or raw.size < 3 or raw.dtype.kind not in 'iu' or len(set(raw.tolist())) != raw.size:
            return False
        idx = raw.astype(int)
        if np.any(idx < 0) or np.any(idx >= len(points)):
            return False
        out = np.asarray(solution['hull_points'], dtype=float)
        if out.shape != (len(idx), 2) or not np.isfinite(out).all() or not np.allclose(out, points[idx], atol=1e-8):
            return False
        hull = ConvexHull(points)
        if set(idx.tolist()) != set(hull.vertices.tolist()):
            return False
        cross = np.cross(np.roll(out, -1, axis=0) - out, np.roll(out, -2, axis=0) - np.roll(out, -1, axis=0))
        return bool(np.all(cross > -1e-9) and np.sum(out[:, 0] * np.roll(out[:, 1], -1) - out[:, 1] * np.roll(out[:, 0], -1)) > 0)
    except Exception:
        return False
