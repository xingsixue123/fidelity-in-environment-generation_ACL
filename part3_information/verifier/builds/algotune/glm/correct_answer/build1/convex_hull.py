import numpy as np


def _finite_points(values):
    points = np.asarray(values, dtype=float)
    return points if points.ndim == 2 and points.shape[1] == 2 and np.all(np.isfinite(points)) else None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        points = _finite_points(problem["points"])
        if points is None or len(points) < 3:
            return False
        vertices = solution["hull_vertices"]
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if hull_points.ndim != 2 or hull_points.shape[1] != 2 or not np.all(np.isfinite(hull_points)):
            return False
        if len(vertices) != len(hull_points) or len(vertices) < 3:
            return False
        indices = []
        for value in vertices:
            if isinstance(value, (bool, np.bool_)) or not float(value).is_integer():
                return False
            index = int(value)
            if index < 0 or index >= len(points) or index in indices:
                return False
            indices.append(index)
        indices = np.asarray(indices, dtype=int)
        if not np.allclose(hull_points, points[indices], rtol=1e-7, atol=1e-9):
            return False

        cycle = np.vstack([hull_points, hull_points[:1]])
        edges = cycle[1:] - cycle[:-1]
        crosses = np.cross(edges, np.roll(edges, -1, axis=0))
        scale = max(1.0, float(np.max(np.linalg.norm(cycle - cycle.mean(axis=0), axis=1))))
        if np.any(crosses <= 1e-10 * scale * scale):
            return False
        point_edges = points[:, None, :] - cycle[None, :-1, :]
        contain_crosses = np.cross(edges[None, :, :], point_edges)
        tolerance = 1e-8 * scale * np.linalg.norm(edges, axis=1)[None, :]
        return bool(np.all(contain_crosses >= -tolerance))
    except Exception:
        return False
