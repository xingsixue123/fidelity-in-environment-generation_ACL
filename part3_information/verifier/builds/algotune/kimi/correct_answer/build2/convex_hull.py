import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        if not np.all(np.isfinite(points)):
            return False
        vertices = solution["hull_vertices"]
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2:
            return False
        if not isinstance(vertices, (list, tuple, np.ndarray)) or np.asarray(vertices).ndim != 1:
            return False
        vertices = list(vertices)
        expected = ConvexHull(points).vertices.tolist()
        count = len(expected)
        if len(vertices) != count or hull_points.shape != (count, 2):
            return False
        if any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)) for v in vertices):
            return False
        vertices = [int(v) for v in vertices]
        if len(set(vertices)) != count or any(v < 0 or v >= len(points) for v in vertices):
            return False
        if set(vertices) != set(expected):
            return False
        if not np.all(np.isfinite(hull_points)):
            return False
        if not np.allclose(hull_points, points[vertices], rtol=1e-10, atol=1e-10):
            return False
        start = expected.index(vertices[0])
        rotated = expected[start:] + expected[:start]
        return vertices == rotated
    except Exception:
        return False
