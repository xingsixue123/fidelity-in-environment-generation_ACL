import numpy as np


def _as_index(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        value = float(value)
        if not np.isfinite(value):
            return None
        rounded = int(round(value))
        if value != rounded:
            return None
        return rounded
    return None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        if 'hull_vertices' not in solution or 'hull_points' not in solution:
            return False

        points = np.asarray(problem['points'], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2:
            return False
        n = points.shape[0]

        hv = solution['hull_vertices']
        hp = solution['hull_points']
        if not isinstance(hv, (list, tuple, np.ndarray)) or not isinstance(hp, (list, tuple, np.ndarray)):
            return False

        hull_vertices = []
        for value in hv:
            idx = _as_index(value)
            if idx is None or idx < 0 or idx >= n:
                return False
            hull_vertices.append(idx)
        if len(hull_vertices) < 3:
            return False
        if len(set(hull_vertices)) != len(hull_vertices):
            return False

        hull_points = np.asarray(hp, dtype=float)
        if hull_points.ndim != 2 or hull_points.shape != (len(hull_vertices), 2):
            return False
        if not np.all(np.isfinite(hull_points)):
            return False
        if not np.allclose(hull_points, points[hull_vertices], rtol=1e-5, atol=1e-6):
            return False

        m = hull_points.shape[0]
        # Counter-clockwise orientation: every turn must be non-negative.
        for i in range(m):
            p1 = hull_points[i]
            p2 = hull_points[(i + 1) % m]
            p3 = hull_points[(i + 2) % m]
            e1 = p2 - p1
            e2 = p3 - p2
            cross = e1[0] * e2[1] - e1[1] * e2[0]
            if cross < 0.0:
                return False

        # Containment: every original point must be left of / on every edge.
        for i in range(m):
            p1 = hull_points[i]
            p2 = hull_points[(i + 1) % m]
            edge = p2 - p1
            rel = points - p1
            cross = edge[0] * rel[:, 1] - edge[1] * rel[:, 0]
            if np.any(cross < -1e-9):
                return False

        return True
    except Exception:
        return False
