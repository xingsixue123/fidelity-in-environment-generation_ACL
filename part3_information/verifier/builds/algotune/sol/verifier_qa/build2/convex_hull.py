import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem['points'], dtype=float)
        raw = solution['hull_vertices']
        if not isinstance(raw, (list, tuple, np.ndarray)):
            return False
        ids = np.asarray(raw)
        if ids.ndim != 1 or len(ids) < 3:
            return False
        if not np.issubdtype(ids.dtype, np.number) or not np.isfinite(ids).all() or np.any(ids != ids.astype(int)):
            return False
        ids = ids.astype(int)
        if len(set(ids.tolist())) != len(ids) or np.any(ids < 0) or np.any(ids >= len(pts)):
            return False
        hull = np.asarray(solution['hull_points'], dtype=float)
        if hull.shape != (len(ids), 2) or not np.isfinite(hull).all() or not np.allclose(hull, pts[ids], rtol=1e-5, atol=1e-6):
            return False
        edges = np.roll(hull, -1, axis=0) - hull
        turns = np.cross(edges, np.roll(edges, -1, axis=0))
        if np.any(turns < 0) or np.sum(np.cross(hull, np.roll(hull, -1, axis=0))) <= 0:
            return False
        for p, e in zip(hull, edges):
            if np.any(np.cross(e, pts-p) < -1e-9):
                return False
        return True
    except Exception:
        return False
