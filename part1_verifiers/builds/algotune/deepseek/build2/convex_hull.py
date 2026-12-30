import numpy as np
from scipy.spatial import ConvexHull


def _same_cycle(a, b):
    if len(a) != len(b) or len(a) == 0:
        return len(a) == len(b)
    for shift in range(len(b)):
        if np.allclose(a, np.roll(b, shift, axis=0), rtol=1e-7, atol=1e-7):
            return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or len(points) < 3:
            return False
        if not np.all(np.isfinite(points)):
            return False
        if not isinstance(solution, dict):
            return False

        raw_vertices = np.asarray(solution.get("hull_vertices"))
        if raw_vertices.ndim != 1 or raw_vertices.size < 3:
            return False
        if raw_vertices.dtype.kind not in "iuf":
            return False
        vertices_float = raw_vertices.astype(float)
        if not np.all(np.isfinite(vertices_float)):
            return False
        vertices = np.rint(vertices_float).astype(int)
        if not np.allclose(vertices_float, vertices, rtol=0.0, atol=1e-8):
            return False
        if np.any(vertices < 0) or np.any(vertices >= len(points)):
            return False
        if len(np.unique(vertices)) != len(vertices):
            return False

        hull_points = np.asarray(solution.get("hull_points"), dtype=float)
        if hull_points.shape != (len(vertices), 2) or not np.all(np.isfinite(hull_points)):
            return False
        if not np.allclose(hull_points, points[vertices], rtol=1e-7, atol=1e-7):
            return False

        hull = ConvexHull(points)
        expected = hull.vertices.copy()
        expected_points = points[expected]
        area2 = float(np.dot(expected_points[:, 0], np.roll(expected_points[:, 1], -1)) -
                      np.dot(expected_points[:, 1], np.roll(expected_points[:, 0], -1)))
        if area2 < 0:
            expected = expected[::-1]
            expected_points = expected_points[::-1]
        if area2 == 0:
            return False
        if not _same_cycle(points[vertices], expected_points):
            return False

        hp = points[vertices]
        orientation = float(np.dot(hp[:, 0], np.roll(hp[:, 1], -1)) -
                            np.dot(hp[:, 1], np.roll(hp[:, 0], -1)))
        return orientation > 0
    except Exception:
        return False
