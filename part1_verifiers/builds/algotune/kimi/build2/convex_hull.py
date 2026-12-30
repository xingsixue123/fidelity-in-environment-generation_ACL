import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or points.shape[0] < 3:
            return False
        if not np.all(np.isfinite(points)) or not isinstance(solution, dict):
            return False
        vertices = solution["hull_vertices"]
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if not isinstance(vertices, (list, tuple, np.ndarray)):
            return False
        if len(vertices) < 3 or hull_points.shape != (len(vertices), 2):
            return False
        indices = []
        for vertex in vertices:
            if isinstance(vertex, (bool, np.bool_)):
                return False
            index = int(vertex)
            if float(vertex) != index or not 0 <= index < len(points):
                return False
            indices.append(index)
        if len(set(indices)) != len(indices):
            return False
        expected = ConvexHull(points).vertices.tolist()
        if len(indices) != len(expected):
            return False
        positions = {vertex: i for i, vertex in enumerate(expected)}
        offset = positions[indices[0]]
        if any(indices[i] != expected[(offset + i) % len(expected)] for i in range(len(expected))):
            return False
        if not np.allclose(hull_points, points[indices], rtol=1e-10, atol=1e-12):
            return False
        return bool(np.all(np.isfinite(hull_points)))
    except BaseException:
        return False
