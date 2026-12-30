import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        ids = np.asarray(solution['hull_vertices'])
        coords = np.asarray(solution['hull_points'], dtype=float)
        if ids.ndim != 1 or len(ids) < 3:
            return False
        if ids.dtype.kind not in 'iu':
            if ids.dtype.kind != 'O' or not all(isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_)) for v in ids.flat):
                return False
            ids = ids.astype(int)
        if len(np.unique(ids)) != len(ids) or np.any(ids < 0) or np.any(ids >= len(points)):
            return False
        if coords.shape != (len(ids), 2) or not np.isfinite(coords).all():
            return False
        if not np.allclose(coords, points[ids], rtol=0, atol=1e-8):
            return False
        if set(ids.tolist()) != set(ConvexHull(points).vertices.tolist()):
            return False
        edges = np.roll(coords, -1, axis=0) - coords
        cross = edges[:, 0] * np.roll(edges[:, 1], -1) - edges[:, 1] * np.roll(edges[:, 0], -1)
        return bool(np.all(cross > 0))
    except BaseException:
        return False
