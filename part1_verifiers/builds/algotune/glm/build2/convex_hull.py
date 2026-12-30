import numpy as np
from scipy.spatial import ConvexHull


def _points(value):
    try:
        result = np.asarray(value, dtype=float)
        return result if result.ndim == 2 and result.shape[1] == 2 and np.all(np.isfinite(result)) else None
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        points = _points(problem["points"])
        if points is None or points.shape[0] < 3 or not isinstance(solution, dict):
            return False
        vertices = np.asarray(solution["hull_vertices"])
        hull_points = _points(solution["hull_points"])
        if vertices.ndim != 1 or hull_points is None:
            return False
        if vertices.size != hull_points.shape[0] or hull_points.shape[0] < 3:
            return False
        if not np.issubdtype(vertices.dtype, np.integer):
            return False
        vertex_list = vertices.astype(int).tolist()
        if len(set(vertex_list)) != len(vertex_list):
            return False
        if any(index < 0 or index >= len(points) for index in vertex_list):
            return False
        if not np.allclose(hull_points, points[vertex_list], rtol=1e-7, atol=1e-9):
            return False
        reference = ConvexHull(points).vertices.tolist()
        if set(vertex_list) != set(reference):
            return False
        polygon = hull_points[np.arange(len(hull_points))]
        shifted = np.roll(polygon, -1, axis=0)
        if float(np.sum(polygon[:, 0] * shifted[:, 1] - polygon[:, 1] * shifted[:, 0])) <= 1e-10:
            return False
        edge = shifted - polygon
        next_edge = np.roll(polygon, -2, axis=0) - shifted
        cross_products = edge[:, 0] * next_edge[:, 1] - edge[:, 1] * next_edge[:, 0]
        scale = max(1.0, float(np.max(np.linalg.norm(edge, axis=1))))
        return bool(np.all(cross_products >= -1e-9 * scale))
    except Exception:
        return False
