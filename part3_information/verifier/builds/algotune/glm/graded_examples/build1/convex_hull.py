import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        vertices = np.asarray(solution["hull_vertices"])
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        n = len(points)
        if points.ndim != 2 or points.shape[1] != 2 or hull_points.ndim != 2 or hull_points.shape[1] != 2:
            return False
        if vertices.ndim != 1 or len(vertices) < 3 or len(vertices) != len(hull_points):
            return False
        if vertices.dtype.kind not in "iu" or np.unique(vertices).size != len(vertices):
            return False
        if np.any(vertices < 0) or np.any(vertices >= n):
            return False
        if not np.allclose(points[vertices], hull_points, rtol=1e-8, atol=1e-10):
            return False
        points = points[np.unique(np.round(points, 14), axis=0, return_index=True)[1]]
        a, b = hull_points, np.roll(hull_points, -1, axis=0)
        edges = b - a
        cross = np.cross(edges, np.roll(edges, -1, axis=0))
        scale = max(1.0, float(np.max(np.abs(edges)))**2)
        if np.any(cross <= 1e-10 * scale):
            return False
        for point in points:
            cross = np.cross(edges, point - a)
            if np.any(cross < -1e-9 * scale):
                return False
        return True
    except Exception:
        return False
