import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        raw_vertices = solution["hull_vertices"]
        raw_points = solution["hull_points"]
        if type(raw_vertices) is not list or len(raw_vertices) < 3:
            return False
        vertices = []
        for value in raw_vertices:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
                return False
            if not np.isfinite(value) or int(value) != value:
                return False
            vertices.append(int(value))
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or len(set(vertices)) != len(vertices):
            return False
        if any(vertex < 0 or vertex >= len(points) for vertex in vertices):
            return False
        if not isinstance(raw_points, (list, tuple)) and type(raw_points) is not np.ndarray:
            return False
        hull_array = np.asarray(raw_points)
        if hull_array.shape != (len(vertices), 2) or hull_array.dtype.kind not in "biuf":
            return False
        hull = np.asarray(hull_array, dtype=float)
        if not np.all(np.isfinite(hull)) or not np.allclose(hull, points[vertices], rtol=1e-5, atol=1e-6):
            return False
        edges = np.roll(hull, -1, axis=0) - hull
        next_edges = np.roll(edges, -1, axis=0)
        turns = edges[:, 0] * next_edges[:, 1] - edges[:, 1] * next_edges[:, 0]
        if np.any(turns < 0.0) or np.sum(turns) <= 0.0:
            return False
        for index, start in enumerate(hull):
            edge = edges[index]
            offsets = points - start
            cross = edge[0] * offsets[:, 1] - edge[1] * offsets[:, 0]
            if np.any(cross < -1e-9):
                return False
        return True
    except Exception:
        return False
