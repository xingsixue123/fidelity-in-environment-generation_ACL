import numpy as np
from scipy.spatial.distance import cdist


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=np.float32)
        queries = np.asarray(problem["queries"], dtype=np.float32)
        indices_raw = solution["indices"]
        distances_raw = solution["distances"]
        if np.iscomplexobj(distances_raw):
            return False
        indices = np.asarray(indices_raw)
        distances = np.asarray(distances_raw, dtype=float)
        count = min(int(problem["k"]), len(points))
        if indices.shape != (len(queries), count) or distances.shape != indices.shape:
            return False
        if not np.issubdtype(indices.dtype, np.integer) or indices.dtype == np.dtype(bool):
            return False
        indices = indices.astype(np.int64, copy=False)
        if np.any(indices < 0) or np.any(indices >= len(points)) or not np.all(np.isfinite(distances)):
            return False
        if np.any(distances < 0.0):
            return False
        euclidean = cdist(queries, points, metric="euclidean")
        squared = euclidean * euclidean
        if not (
            np.allclose(distances, euclidean[np.arange(len(queries))[:, None], indices], rtol=2e-4, atol=2e-5)
            or np.allclose(distances, squared[np.arange(len(queries))[:, None], indices], rtol=2e-4, atol=2e-6)
        ):
            return False
        for row in range(len(queries)):
            selected = indices[row]
            if len(np.unique(selected)) != count:
                return False
            actual = euclidean[row, selected]
            if np.any(np.diff(actual) < -2e-5 * max(1.0, float(np.max(actual, initial=0.0)))):
                return False
            if count < len(points):
                cutoff = float(np.partition(euclidean[row], count - 1)[count - 1])
                if np.max(actual, initial=0.0) > cutoff + 2e-5 * max(1.0, cutoff):
                    return False
        return True
    except Exception:
        return False
