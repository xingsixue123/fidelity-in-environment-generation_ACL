import numpy as np
from scipy.spatial import ConvexHull


def _as_int_index(value):
    if isinstance(value, (bool, np.bool_)):
        return None
    try:
        integer = int(value)
    except Exception:
        return None
    if value != integer:
        return None
    return integer


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or len(points) == 0:
            return False
        if not np.all(np.isfinite(points)):
            return False

        raw_vertices = solution["hull_vertices"]
        raw_hull_points = solution["hull_points"]
        if isinstance(raw_vertices, np.ndarray):
            raw_vertices = raw_vertices.tolist()
        if isinstance(raw_hull_points, np.ndarray):
            raw_hull_points = raw_hull_points.tolist()
        if not isinstance(raw_vertices, (list, tuple)) or not isinstance(raw_hull_points, (list, tuple)):
            return False

        vertices = [_as_int_index(v) for v in raw_vertices]
        if any(v is None for v in vertices):
            return False
        if len(vertices) != len(raw_hull_points) or len(vertices) < 3:
            return False
        if len(set(vertices)) != len(vertices):
            return False
        if any(v < 0 or v >= len(points) for v in vertices):
            return False

        hull_points = np.asarray(raw_hull_points, dtype=float)
        if hull_points.shape != (len(vertices), 2) or not np.all(np.isfinite(hull_points)):
            return False
        scale = max(1.0, float(np.max(np.abs(points))))
        if not np.allclose(hull_points, points[vertices], rtol=1e-8, atol=1e-8 * scale):
            return False

        try:
            reference = ConvexHull(points)
        except Exception:
            return False
        reference_vertices = {int(v) for v in reference.vertices}
        if set(vertices) != reference_vertices:
            return False

        polygon = points[vertices]
        x = polygon[:, 0]
        y = polygon[:, 1]
        signed_area2 = float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
        if signed_area2 <= 1e-12 * scale * scale:
            return False

        m = len(polygon)
        for i in range(m):
            edge = polygon[(i + 1) % m] - polygon[i]
            nxt = polygon[(i + 2) % m] - polygon[(i + 1) % m]
            cross = float(edge[0] * nxt[1] - edge[1] * nxt[0])
            if cross <= 1e-12 * scale * scale:
                return False

        tol = 1e-9 * scale * scale
        for i in range(m):
            a = polygon[i]
            b = polygon[(i + 1) % m]
            edge = b - a
            rel = points - a
            cross = edge[0] * rel[:, 1] - edge[1] * rel[:, 0]
            if np.any(cross < -tol):
                return False
        return True
    except Exception:
        return False
