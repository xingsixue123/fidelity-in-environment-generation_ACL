"""Validator for the k-nearest-neighbour task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        n_points = points.shape[0]
        n_queries = queries.shape[0]
        k = min(int(problem["k"]), n_points)
        if k <= 0:
            return False
        if not isinstance(solution, dict):
            return False
        indices = np.asarray(solution.get("indices"))
        distances = np.asarray(solution.get("distances"), dtype=float)
        if indices.shape != (n_queries, k) or distances.shape != (n_queries, k):
            return False
        if not np.all(np.isfinite(distances)):
            return False
        if not np.all(np.isfinite(indices)):
            return False
        if np.max(np.abs(indices - np.round(indices))) > 1e-9:
            return False
        indices = indices.astype(np.int64)
        if np.any(indices < 0) or np.any(indices >= n_points):
            return False
        for row in indices:
            if len(np.unique(row)) != k:
                return False

        # The reference reports squared L2 distances (faiss IndexFlatL2), while the
        # task text describes Euclidean distances.  Accept a consistent output in
        # either convention.
        p2 = np.sum(points * points, axis=1)
        q2 = np.sum(queries * queries, axis=1)
        D = q2[:, None] - 2.0 * queries @ points.T + p2[None, :]
        D = np.maximum(D, 0.0)

        rtol, atol = 1e-4, 1e-6
        row_ids = np.arange(n_queries)[:, None]
        for matrix in (D, np.sqrt(D)):
            true_sorted = np.sort(matrix, axis=1)[:, :k]
            scale = max(1.0, float(np.max(np.abs(true_sorted)))) if true_sorted.size else 1.0
            tol = rtol * scale + atol
            reported_sorted = np.sort(distances, axis=1)
            if np.any(np.abs(reported_sorted - true_sorted) > tol):
                continue
            if np.any(distances[:, :-1] > distances[:, 1:] + tol):
                continue
            reported_d = matrix[row_ids, indices]
            if np.any(np.abs(reported_d - distances) > tol):
                continue
            return True
        return False
    except Exception:
        return False
