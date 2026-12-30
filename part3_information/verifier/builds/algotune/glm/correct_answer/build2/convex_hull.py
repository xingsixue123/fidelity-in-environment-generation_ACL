import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution):
    try:
        points = np.asarray(problem["points"], dtype=float)
        vertices = [int(vertex) for vertex in solution["hull_vertices"]]
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if not vertices or min(vertices) < 0 or max(vertices) >= len(points):
            return False
        if len(vertices) != len(set(vertices)):
            return False
        if hull_points.shape != (len(vertices), 2):
            return False
        if not np.allclose(hull_points, points[vertices], atol=1e-7, rtol=1e-7):
            return False
        reference_vertices = ConvexHull(points).vertices.tolist()
        if len(vertices) != len(reference_vertices):
            return False
        reference_points = points[reference_vertices]
        area = np.sum(
            hull_points[:, 0] * np.roll(hull_points[:, 1], -1)
            - np.roll(hull_points[:, 0], -1) * hull_points[:, 1]
        )
        scale = max(1.0, np.max(np.abs(hull_points)))
        if area <= 1e-10 * scale**2:
            return False
        return any(
            np.allclose(hull_points, np.roll(reference_points, -start, axis=0), atol=1e-7, rtol=1e-7)
            for start in range(len(reference_vertices))
        )
    except Exception:
        return False

