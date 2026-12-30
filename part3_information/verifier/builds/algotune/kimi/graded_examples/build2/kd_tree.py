import faiss
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=np.float32)
        queries = np.asarray(problem["queries"], dtype=np.float32)
        indices = np.asarray(solution["indices"])
        distances = np.asarray(solution["distances"], dtype=float)
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        count = min(int(problem["k"]), len(points))
        if indices.shape != (len(queries), count) or distances.shape != indices.shape:
            return False
        if not np.all(np.isfinite(points)) or not np.all(np.isfinite(queries)) or not np.all(np.isfinite(distances)):
            return False
        if not np.issubdtype(indices.dtype, np.integer):
            return False
        indices = indices.astype(np.int64, copy=False)
        if np.any(indices < 0) or np.any(indices >= len(points)):
            return False
        index = faiss.IndexFlatL2(points.shape[1])
        index.add(points)
        expected_distances, _ = index.search(queries, count)
        for row in range(len(queries)):
            if len(set(indices[row].tolist())) != count:
                return False
            actual = np.sum((points[indices[row]] - queries[row]) ** 2, axis=1, dtype=np.float32)
            if not np.allclose(distances[row], actual, rtol=2e-5, atol=2e-6):
                return False
            if np.any(np.diff(distances[row]) < -2e-5 * (1.0 + np.abs(distances[row, :-1]))):
                return False
            cutoff = float(expected_distances[row, -1])
            if np.any(distances[row] > cutoff + 2e-5 * (1.0 + abs(cutoff))):
                return False
        return True
    except BaseException:
        return False
