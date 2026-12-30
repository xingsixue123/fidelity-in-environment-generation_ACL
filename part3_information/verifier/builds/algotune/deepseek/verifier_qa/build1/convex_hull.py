import numpy as np


def _integral(value):
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        v = float(value)
        if np.isfinite(v) and abs(v - round(v)) <= 1e-9:
            return int(round(v))
    return None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "points" not in problem:
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or points.shape[0] < 3:
            return False
        if not np.all(np.isfinite(points)):
            return False
        if "hull_vertices" not in solution or "hull_points" not in solution:
            return False

        raw_vertices = solution["hull_vertices"]
        if not isinstance(raw_vertices, (list, tuple, np.ndarray)):
            return False
        vertices = [_integral(v) for v in raw_vertices]
        if any(v is None for v in vertices):
            return False
        n = len(points)
        if len(vertices) < 3 or len(set(vertices)) != len(vertices):
            return False
        if any(v < 0 or v >= n for v in vertices):
            return False

        hull = np.asarray(solution["hull_points"], dtype=float)
        if hull.shape != (len(vertices), 2) or not np.all(np.isfinite(hull)):
            return False
        if not np.allclose(hull, points[vertices], rtol=1e-5, atol=1e-6):
            return False
        if any(np.linalg.norm(hull[i] - hull[j]) <= 0.0 for i in range(len(hull)) for j in range(i)):
            return False

        area2 = 0.0
        for i in range(len(hull)):
            x1, y1 = hull[i]
            x2, y2 = hull[(i + 1) % len(hull)]
            area2 += x1 * y2 - x2 * y1
        if area2 <= 0.0:
            return False

        h = len(hull)
        for i in range(h):
            e1 = hull[(i + 1) % h] - hull[i]
            e2 = hull[(i + 2) % h] - hull[(i + 1) % h]
            cross = e1[0] * e2[1] - e1[1] * e2[0]
            if cross < 0.0:
                return False

        for i in range(h):
            p1 = hull[i]
            p2 = hull[(i + 1) % h]
            edge = p2 - p1
            cross = edge[0] * (points[:, 1] - p1[1]) - edge[1] * (points[:, 0] - p1[0])
            if np.any(cross < -1e-9):
                return False
        return True
    except Exception:
        return False
