import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not all(k in solution for k in ("hull_vertices", "hull_points")):
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2:
            return False
        vertex_values = solution["hull_vertices"]
        if isinstance(vertex_values, np.ndarray):
            vertex_values = vertex_values.tolist()
        if not isinstance(vertex_values, list) or len(vertex_values) < 3:
            return False
        if not all(isinstance(v, (int, np.integer, float, np.floating)) and float(v).is_integer() for v in vertex_values):
            return False
        vertices = np.asarray(vertex_values, dtype=int)
        if len(set(vertices.tolist())) != len(vertices) or np.any(vertices < 0) or np.any(vertices >= len(points)):
            return False
        point_values = solution["hull_points"]
        hull_points = np.asarray(point_values, dtype=float)
        expected = points[vertices]
        if hull_points.shape != expected.shape or not np.all(np.isfinite(hull_points)):
            return False
        if np.any(np.abs(hull_points - expected) > 1e-6 + 1e-5 * np.abs(expected)):
            return False
        for i in range(len(vertices)):
            previous = hull_points[i]
            current = hull_points[(i + 1) % len(vertices)]
            following = hull_points[(i + 2) % len(vertices)]
            cross = np.cross(current - previous, following - current)
            if cross < -1e-12:
                return False
        for point in points:
            for i in range(len(vertices)):
                edge_start = hull_points[i]
                edge_end = hull_points[(i + 1) % len(vertices)]
                cross = np.cross(edge_end - edge_start, point - edge_start)
                if cross < -1e-9:
                    return False
        return True
    except Exception:
        return False
