import numbers
import numpy as np
from scipy.spatial import ConvexHull


def _as_real(value):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    if array.dtype.kind not in "iuf":
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        raw_vertices = solution["hull_vertices"]
        hull_points = _as_real(solution["hull_points"])
        if points.ndim != 2 or points.shape[1] != 2 or not np.all(np.isfinite(points)):
            return False
        expected = ConvexHull(points).vertices.tolist()
        vertices_array = np.asarray(raw_vertices, dtype=object)
        if vertices_array.ndim != 1 or len(vertices_array) != len(expected) or hull_points.shape != (len(expected), 2):
            return False
        vertices = []
        for value in vertices_array:
            if not isinstance(value, numbers.Integral) or isinstance(value, (bool, np.bool_)):
                return False
            index = int(value)
            if index < 0 or index >= len(points):
                return False
            vertices.append(index)
        if set(vertices) != set(expected):
            return False
        start = vertices.index(expected[0])
        if vertices[start:] + vertices[:start] != expected:
            return False
        if not np.all(np.isfinite(hull_points)):
            return False
        return bool(np.allclose(hull_points, points[vertices], rtol=1e-9, atol=1e-9))
    except Exception:
        return False
