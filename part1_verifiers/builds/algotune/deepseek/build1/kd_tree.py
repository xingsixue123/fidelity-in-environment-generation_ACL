import faiss
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if not np.all(np.isfinite(points)) or not np.all(np.isfinite(queries)):
            return False
        if k <= 0 or k > len(points) or not isinstance(solution, dict):
            return False
        ind = np.asarray(solution["indices"])
        dist = np.asarray(solution["distances"], dtype=float)
        if ind.shape != (len(queries), k) or dist.shape != (len(queries), k):
            return False
        if not np.all(np.isfinite(dist)):
            return False
        if np.any(ind != np.round(ind)):
            return False
        ind = ind.astype(int)
        if np.any((ind < 0) | (ind >= len(points))):
            return False

        index = faiss.IndexFlatL2(points.shape[1])
        index.add(points.astype(np.float32))
        expected_dist, _ = index.search(queries.astype(np.float32), k)
        expected_dist = np.asarray(expected_dist, dtype=float)

        for q in range(len(queries)):
            ids = ind[q]
            if len(np.unique(ids)) != k:
                return False
            chosen_d2 = np.sort(np.sum((points[ids] - queries[q]) ** 2, axis=1))
            ref_d2 = np.sort(expected_dist[q])
            scale = max(1.0, float(np.max(ref_d2)))
            if not np.allclose(chosen_d2, ref_d2, rtol=1e-4, atol=1e-4 * scale):
                return False
            reported = dist[q]
            if np.any(np.diff(reported) < -1e-6 * max(1.0, float(np.max(np.abs(reported))))):
                return False
            tol = 1e-4 * scale
            as_squared = np.allclose(reported, chosen_d2, rtol=1e-4, atol=tol)
            as_euclidean = np.allclose(reported, np.sqrt(chosen_d2), rtol=1e-4, atol=tol)
            if not (as_squared or as_euclidean):
                return False
        return True
    except Exception:
        return False
