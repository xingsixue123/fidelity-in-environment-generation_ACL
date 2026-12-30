import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or 'indices' not in solution or 'distances' not in solution:
            return False
        points = np.asarray(problem['points'], dtype=float)
        queries = np.asarray(problem['queries'], dtype=float)
        k = int(problem['k'])
        if points.ndim != 2 or queries.ndim != 2:
            return False
        n_points = points.shape[0]
        n_queries = queries.shape[0]
        dim = points.shape[1]
        if queries.shape[1] != dim or k <= 0:
            return False
        if n_points == 0:
            return False

        indices = solution['indices']
        distances = solution['distances']
        if not isinstance(indices, (list, tuple, np.ndarray)) or len(indices) != n_queries:
            return False
        if not isinstance(distances, (list, tuple, np.ndarray)) or len(distances) != n_queries:
            return False

        for qi in range(n_queries):
            row_idx = indices[qi]
            row_dist = distances[qi]
            if not isinstance(row_idx, (list, tuple, np.ndarray)) or len(row_idx) != k:
                return False
            if not isinstance(row_dist, (list, tuple, np.ndarray)) or len(row_dist) != k:
                return False

            seen = set()
            answer_indices = []
            answer_dists = []
            for value in row_idx:
                # Integral floats are NOT accepted for kd-tree indices.
                if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
                    return False
                idx = int(value)
                if idx < 0 or idx >= n_points or idx in seen:
                    return False
                seen.add(idx)
                answer_indices.append(idx)

            for value in row_dist:
                try:
                    d = float(value)
                except Exception:
                    return False
                if not np.isfinite(d) or d < 0.0:
                    return False
                answer_dists.append(d)

            # Distances must be sorted ascending (within 1e-5).
            arr = np.asarray(answer_dists, dtype=float)
            if np.any(arr[1:] < arr[:-1] - 1e-5):
                return False

            # Each reported distance must equal the squared distance to the
            # returned point.
            q = queries[qi]
            for idx, d in zip(answer_indices, answer_dists):
                true_sq = float(np.sum((points[idx] - q) ** 2))
                if abs(d - true_sq) > 1e-4 + 1e-4 * abs(true_sq):
                    return False

            # And the multiset of distances must match the exact top-k.
            all_sq = np.sum((points - q) ** 2, axis=1)
            exact = np.sort(all_sq)[:k]
            got_sorted = np.sort(arr)
            if not np.allclose(got_sorted, exact, rtol=1e-4, atol=1e-4):
                return False

        return True
    except Exception:
        return False
