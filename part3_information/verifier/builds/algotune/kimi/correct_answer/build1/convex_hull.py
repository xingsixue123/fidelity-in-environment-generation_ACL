import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        raw = np.asarray(solution["hull_vertices"])
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or raw.ndim != 1:
            return False
        if not np.issubdtype(raw.dtype, np.integer) or np.issubdtype(raw.dtype, np.bool_):
            return False
        vertices = raw.astype(np.int64, copy=False)
        h = len(vertices)
        if h < 3 or hull_points.shape != (h, 2) or len(set(vertices.tolist())) != h:
            return False
        if np.any(vertices < 0) or np.any(vertices >= len(points)):
            return False
        if not np.allclose(hull_points, points[vertices], rtol=1e-8, atol=1e-10):
            return False
        expected = ConvexHull(points).vertices
        if h != len(expected):
            return False
        expected = np.asarray(expected)
        position = int(np.flatnonzero(expected == vertices[0])[0])
        expected = np.roll(expected, -position)
        if not np.array_equal(vertices, expected):
            return False
        return True
    except Exception:
        return False
