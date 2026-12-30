import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        vertices = solution["hull_vertices"]
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or not np.all(np.isfinite(points)):
            return False
        if not isinstance(vertices, (list, tuple, np.ndarray)) or len(vertices) < 1:
            return False
        indices = []
        for value in vertices:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                return False
            indices.append(int(value))
        indices = np.asarray(indices, dtype=int)
        if len(set(indices.tolist())) != len(indices) or np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        if hull_points.shape != (len(indices), 2) or not np.array_equal(hull_points, points[indices]):
            return False
        if len(points) <= 2:
            return bool(np.array_equal(np.sort(indices), np.arange(len(points))))
        expected = ConvexHull(points).vertices
        if len(indices) != len(expected) or set(indices.tolist()) != set(expected.tolist()):
            return False
        if len(indices) < 3:
            return False
        offset = int(np.flatnonzero(expected == indices[0])[0])
        expected = np.roll(expected, -offset)
        return bool(np.array_equal(indices, expected))
    except BaseException:
        return False
