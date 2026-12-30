import numpy as np
from scipy.spatial import cKDTree


def _integer_index(value):
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    return None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "indices" not in solution or "distances" not in solution:
            return False
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        k = int(problem["k"])
        if points.ndim != 2 or queries.ndim != 2 or points.shape[0] == 0:
            return False
        if queries.shape[1] != points.shape[1] or k <= 0:
            return False
        if not (np.all(np.isfinite(points)) and np.all(np.isfinite(queries))):
            return False

        k_eff = min(k, points.shape[0])
        raw_indices = solution["indices"]
        if not isinstance(raw_indices, (list, tuple, np.ndarray)):
            return False
        ind_arr = np.asarray(raw_indices)
        if ind_arr.ndim != 2 or ind_arr.shape[0] != queries.shape[0] or ind_arr.shape[1] != k_eff:
            return False
        indices = []
        for row in raw_indices:
            if len(row) != k_eff:
                return False
            out_row = []
            for v in row:
                iv = _integer_index(v)
                if iv is None:
                    return False
                out_row.append(iv)
            indices.append(out_row)
        indices = np.asarray(indices, dtype=int)
        if np.any(indices < 0) or np.any(indices >= points.shape[0]):
            return False
        if any(len(set(row.tolist())) != k_eff for row in indices):
            return False

        distances = np.asarray(solution["distances"], dtype=float)
        if distances.shape != (queries.shape[0], k_eff):
            return False
        if not np.all(np.isfinite(distances)):
            return False
        if np.any(distances < -1e-8):
            return False

        tree = cKDTree(points)
        exact_dist, _ = tree.query(queries, k=k_eff)
        exact_sq = np.asarray(exact_dist, dtype=float) ** 2
        exact_sq = exact_sq.reshape(queries.shape[0], k_eff)

        for q in range(queries.shape[0]):
            row = distances[q]
            if np.any(np.diff(row) < -1e-5):
                return False
            if not np.allclose(row, exact_sq[q], rtol=1e-4, atol=1e-4):
                return False
            returned_sq = np.sum((points[indices[q]] - queries[q]) ** 2, axis=1)
            if not np.allclose(row, returned_sq, rtol=1e-4, atol=1e-4):
                return False
        return True
    except Exception:
        return False
