import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        ids = np.asarray(solution['hull_vertices'])
        hull_points = np.asarray(solution['hull_points'], dtype=float)
        ref = ConvexHull(points).vertices
        h = len(ref)
        if ids.shape != (h,) or not np.issubdtype(ids.dtype, np.integer) or hull_points.shape != (h, 2):
            return False
        if np.any(ids < 0) or np.any(ids >= len(points)) or len(set(ids.tolist())) != h or not np.isfinite(hull_points).all():
            return False
        if not np.allclose(hull_points, points[ids], rtol=0, atol=1e-10):
            return False
        # A hull cycle may start at any vertex. Its direction must be CCW.
        ref_points = points[ref]
        start = np.flatnonzero(np.all(np.isclose(ref_points, hull_points[0], rtol=0, atol=1e-10), axis=1))
        if len(start) != 1:
            return False
        ordered = np.roll(ref_points, -int(start[0]), axis=0)
        return bool(np.allclose(hull_points, ordered, rtol=0, atol=1e-10))
    except Exception:
        return False
