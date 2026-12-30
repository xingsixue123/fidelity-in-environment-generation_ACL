import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        if not {"hull_vertices", "hull_points"}.issubset(solution):
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or not np.all(np.isfinite(points)):
            return False
        n = len(points)
        vertices = np.asarray(solution["hull_vertices"])
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if vertices.ndim != 1 or hull_points.shape != (len(vertices), 2):
            return False
        if vertices.size < min(3, n):
            return False
        if not np.all(np.isfinite(hull_points)):
            return False
        integer_vertices = np.rint(vertices)
        if np.any(np.abs(vertices - integer_vertices) > 1e-9):
            return False
        vertices = integer_vertices.astype(int)
        if len(np.unique(vertices)) != len(vertices) or np.any(vertices < 0) or np.any(vertices >= n):
            return False
        if not np.allclose(hull_points, points[vertices], rtol=1e-8, atol=1e-9):
            return False

        previous = points[vertices]
        following = np.roll(previous, -1, axis=0)
        edge = following - previous
        cross = edge[:, 0] * np.roll(edge, -1, axis=0)[:, 1] - edge[:, 1] * np.roll(edge, -1, axis=0)[:, 0]
        if np.any(cross <= 1e-10):
            return False
        area2 = np.sum(previous[:, 0] * following[:, 1] - previous[:, 1] * following[:, 0])
        if area2 <= 1e-12:
            return False
        for point in points:
            relative = point - previous
            turning = edge[:, 0] * relative[:, 1] - edge[:, 1] * relative[:, 0]
            if np.any(turning < -1e-8 * (1.0 + area2)):
                return False
        return True
    except Exception:
        return False
