import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        queries = np.asarray(problem["queries"], dtype=float)
        count = int(problem["k"])
        indices = np.asarray(solution["indices"], dtype=object)
        distances = np.asarray(solution["distances"], dtype=float)
        if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1]:
            return False
        if count < 1 or count > len(points) or indices.shape != (len(queries), count) or distances.shape != indices.shape:
            return False
        if not np.all(np.isfinite(points)) or not np.all(np.isfinite(queries)) or not np.all(np.isfinite(distances)):
            return False
        euclidean_mode = True
        squared_mode = True
        for row in range(len(queries)):
            row_indices = []
            for value in indices[row]:
                if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                    return False
                row_indices.append(int(value))
            if len(set(row_indices)) != count or any(index < 0 or index >= len(points) for index in row_indices):
                return False
            all_distances = np.linalg.norm(points - queries[row], axis=1)
            actual = all_distances[row_indices]
            reported = distances[row]
            if np.any(reported[1:] < reported[:-1] - 1e-7 * (1 + np.abs(reported[:-1]))):
                return False
            euclidean_mode &= bool(np.allclose(reported, actual, rtol=1e-4, atol=1e-5))
            squared_mode &= bool(np.allclose(reported, actual**2, rtol=1e-4, atol=1e-6))
            cutoff = float(np.partition(all_distances, count - 1)[count - 1])
            if np.any(actual > cutoff + 1e-6 * (1.0 + cutoff)):
                return False
        return euclidean_mode or squared_mode
    except Exception:
        return False
