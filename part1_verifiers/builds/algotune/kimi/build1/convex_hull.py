import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        vertices = solution["hull_vertices"]
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or len(points) < 3 or not np.all(np.isfinite(points)):
            return False
        if not isinstance(vertices, (list, tuple, np.ndarray)) or len(vertices) < 3:
            return False
        indices = []
        for vertex in vertices:
            if isinstance(vertex, (bool, np.bool_)) or not isinstance(vertex, (int, np.integer)):
                return False
            indices.append(int(vertex))
        expected = ConvexHull(points).vertices.tolist()
        if len(indices) != len(expected) or len(set(indices)) != len(indices):
            return False
        if any(index < 0 or index >= len(points) for index in indices):
            return False
        start = expected.index(indices[0]) if indices[0] in expected else -1
        if start < 0 or indices != expected[start:] + expected[:start]:
            return False
        if hull_points.shape != (len(indices), 2) or not np.all(np.isfinite(hull_points)):
            return False
        return bool(np.allclose(hull_points, points[indices], rtol=1e-9, atol=1e-10))
    except Exception:
        return False
