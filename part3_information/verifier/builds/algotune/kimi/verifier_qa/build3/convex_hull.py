import numpy as np


def _check(problem, solution):
    if not isinstance(solution, dict) or 'hull_vertices' not in solution or 'hull_points' not in solution:
        return False
    points = np.asarray(problem['points'], dtype=float)
    if points.ndim != 2 or points.shape[1] != 2 or not np.all(np.isfinite(points)):
        return False
    raw_vertices = solution['hull_vertices']
    if not isinstance(raw_vertices, (list, tuple, np.ndarray)):
        return False
    values = np.asarray(raw_vertices, dtype=object)
    if values.ndim != 1 or len(values) < 3:
        return False
    vertices = []
    for value in values:
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
            return False
        number = float(value)
        if not np.isfinite(number) or number != np.floor(number):
            return False
        vertices.append(int(number))
    if len(set(vertices)) != len(vertices) or any(v < 0 or v >= len(points) for v in vertices):
        return False
    hull_points = np.asarray(solution['hull_points'], dtype=float)
    if hull_points.shape != (len(vertices), 2) or not np.all(np.isfinite(hull_points)):
        return False
    if not np.allclose(hull_points, points[vertices], rtol=1e-5, atol=1e-6):
        return False
    edges = np.roll(hull_points, -1, axis=0) - hull_points
    following = np.roll(edges, -1, axis=0)
    turns = edges[:, 0] * following[:, 1] - edges[:, 1] * following[:, 0]
    if np.any(turns < 0):
        return False
    area_twice = np.sum(hull_points[:, 0] * np.roll(hull_points[:, 1], -1) - hull_points[:, 1] * np.roll(hull_points[:, 0], -1))
    if area_twice <= 0:
        return False
    p1 = hull_points[:, None, :]
    p2 = np.roll(hull_points, -1, axis=0)[:, None, :]
    q = points[None, :, :]
    edge = p2 - p1
    relative = q - p1
    cross = edge[..., 0] * relative[..., 1] - edge[..., 1] * relative[..., 0]
    return bool(np.all(cross >= -1e-9))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
