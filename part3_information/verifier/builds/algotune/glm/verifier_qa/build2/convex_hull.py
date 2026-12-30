import numpy as np
from _validator_common import integer_index


def is_solution(problem, solution):
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        points = np.asarray(problem.get("points"), dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or points.shape[0] < 3 or not np.all(np.isfinite(points)):
            return False
        vertices = solution.get("hull_vertices")
        hull_points = solution.get("hull_points")
        if not isinstance(vertices, list) or not isinstance(hull_points, list) or len(vertices) != len(hull_points):
            return False
        if len(vertices) < 3 or len(vertices) > len(points):
            return False
        indices = []
        for value in vertices:
            index = integer_index(value, len(points), allow_integral_float=True)
            if index is None or index in indices:
                return False
            indices.append(index)
        reported = np.asarray(hull_points, dtype=float)
        if reported.shape != (len(indices), 2) or not np.all(np.isfinite(reported)):
            return False
        if not np.allclose(reported, points[indices], rtol=1e-5, atol=1e-6):
            return False
        for index in range(len(indices)):
            before, current, after = reported[index - 1], reported[index], reported[(index + 1) % len(indices)]
            if np.cross(after - current, before - current) < 0.0:
                return False
        for point in points:
            for index in range(len(reported)):
                first, second = reported[index], reported[(index + 1) % len(reported)]
                if np.cross(second - first, point - first) < -1e-9:
                    return False
        return True
    except Exception:
        return False
