from numbers import Real

import numpy as np


def _cross(a, b):
    return float(a[0] * b[1] - a[1] * b[0])


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "hull_vertices" not in solution or "hull_points" not in solution:
            return False
        points = np.asarray(problem["points"], dtype=float)
        raw_vertices = solution["hull_vertices"]
        raw_hull = solution["hull_points"]
        if type(raw_vertices) is not list or len(raw_vertices) < 3:
            return False
        vertices = []
        for value in raw_vertices:
            if not isinstance(value, Real) or not np.isfinite(value) or float(value) != int(value):
                return False
            vertices.append(int(value))
        if len(set(vertices)) != len(vertices) or any(i < 0 or i >= len(points) for i in vertices):
            return False
        if type(raw_hull) is not np.ndarray and not isinstance(raw_hull, (list, tuple)):
            return False
        hull = np.asarray(raw_hull, dtype=float)
        if hull.shape != (len(vertices), 2) or not np.all(np.isfinite(hull)):
            return False
        if not np.allclose(hull, points[vertices], rtol=1e-5, atol=1e-6):
            return False
        crosses = []
        for i in range(len(hull)):
            edge = hull[(i + 1) % len(hull)] - hull[i]
            next_edge = hull[(i + 2) % len(hull)] - hull[(i + 1) % len(hull)]
            crosses.append(_cross(edge, next_edge))
        if any(value < 0.0 for value in crosses) or not any(value > 0.0 for value in crosses):
            return False
        for i in range(len(hull)):
            start = hull[i]
            edge = hull[(i + 1) % len(hull)] - start
            offsets = points - start
            crosses = edge[0] * offsets[:, 1] - edge[1] * offsets[:, 0]
            if np.any(crosses < -1e-9):
                return False
        return True
    except Exception:
        return False
