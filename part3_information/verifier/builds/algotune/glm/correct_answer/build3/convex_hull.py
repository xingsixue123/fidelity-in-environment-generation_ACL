import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        vertices = np.asarray(solution["hull_vertices"], dtype=float)
        hull_points = np.asarray(solution["hull_points"], dtype=float)
    except Exception:
        return False

    try:
        if points.ndim != 2 or points.shape[1] != 2 or vertices.ndim != 1:
            return False
        if vertices.size < 3 or not np.isfinite(points).all():
            return False
        if not np.all(vertices == np.floor(vertices)):
            return False
        vertices = vertices.astype(int)
        if np.any(vertices < 0) or np.any(vertices >= len(points)):
            return False
        if np.unique(vertices).size != vertices.size:
            return False
        polygon = points[vertices]
        if hull_points.shape != polygon.shape or not np.allclose(hull_points, polygon, rtol=1e-8, atol=1e-10):
            return False
        previous = polygon
        current = np.roll(polygon, -1, axis=0)
        next_points = np.roll(polygon, -2, axis=0)
        first_cross = np.cross(current - previous, next_points - current)
        if first_cross[0] <= 0 or np.any(first_cross < -1e-9 * max(1.0, np.max(np.abs(points)))):
            return False
        tolerance = 1e-9 * max(1.0, np.max(np.abs(points)))
        for index in range(vertices.size):
            edge_start = polygon[index]
            edge_end = polygon[(index + 1) % vertices.size]
            cross = np.cross(edge_end - edge_start, points - edge_start)
            if np.any(cross < -tolerance):
                return False
        return True
    except Exception:
        return False
