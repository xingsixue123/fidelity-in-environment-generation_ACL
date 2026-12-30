import numbers
import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        vertices = solution["hull_vertices"]
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if not isinstance(vertices, (list, tuple, np.ndarray)) or any(isinstance(i, (bool, np.bool_)) or not isinstance(i, numbers.Integral) for i in vertices):
            return False
        indices = [int(i) for i in vertices]
        if len(indices) < 3 or len(set(indices)) != len(indices) or any(i < 0 or i >= len(points) for i in indices):
            return False
        if hull_points.shape != (len(indices), 2) or not np.all(np.isfinite(hull_points)):
            return False
        if not np.allclose(hull_points, points[indices], rtol=0.0, atol=1e-9):
            return False
        expected = set(int(i) for i in ConvexHull(points).vertices)
        if set(indices) != expected:
            return False
        hull = points[indices]
        following = np.roll(hull, -1, axis=0)
        after = np.roll(hull, -2, axis=0)
        first = following - hull
        second = after - following
        cross = first[:, 0] * second[:, 1] - first[:, 1] * second[:, 0]
        area = float(np.sum(hull[:, 0] * following[:, 1] - hull[:, 1] * following[:, 0]))
        return bool(area > 0.0 and np.all(cross > 1e-12))
    except Exception:
        return False
