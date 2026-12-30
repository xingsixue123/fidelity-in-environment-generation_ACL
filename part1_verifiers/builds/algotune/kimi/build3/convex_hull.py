import numpy as np
from scipy.spatial import ConvexHull


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        indices_raw = solution["hull_vertices"]
        hull_points = np.asarray(solution["hull_points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 2 or not isinstance(indices_raw, (list, tuple, np.ndarray)):
            return False
        indices = np.asarray(indices_raw)
        if indices.ndim != 1 or indices.dtype.kind not in "iu" or len(indices) < 3:
            return False
        indices = indices.astype(int)
        if len(set(indices.tolist())) != len(indices) or np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        if hull_points.shape != (len(indices), 2) or not np.all(np.isfinite(hull_points)):
            return False
        if not np.allclose(hull_points, points[indices], rtol=1e-9, atol=1e-9):
            return False
        reference = ConvexHull(points)
        if set(indices.tolist()) != set(reference.vertices.tolist()):
            return False
        reference_indices = reference.vertices.tolist()
        offset = reference_indices.index(int(indices[0]))
        expected = reference_indices[offset:] + reference_indices[:offset]
        return bool(np.array_equal(indices, expected))
    except Exception:
        return False
