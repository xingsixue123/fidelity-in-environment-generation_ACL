import numpy as np


def _check(problem, solution):
    if not isinstance(solution, dict) or 'indices' not in solution or 'distances' not in solution:
        return False
    points = np.asarray(problem['points'], dtype=float)
    queries = np.asarray(problem['queries'], dtype=float)
    k = int(problem['k'])
    if points.ndim != 2 or queries.ndim != 2 or points.shape[1] != queries.shape[1] or k < 1 or k > len(points):
        return False
    if not np.all(np.isfinite(points)) or not np.all(np.isfinite(queries)):
        return False
    raw_indices = solution['indices']
    raw_distances = solution['distances']
    if not isinstance(raw_indices, (list, tuple, np.ndarray)) or not isinstance(raw_distances, (list, tuple, np.ndarray)):
        return False
    index_object = np.asarray(raw_indices, dtype=object)
    distances = np.asarray(raw_distances, dtype=float)
    if index_object.shape != (len(queries), k) or distances.shape != (len(queries), k):
        return False
    if not np.all(np.isfinite(distances)) or np.any(distances < 0):
        return False
    if np.any(np.diff(distances, axis=1) < -1e-5):
        return False
    indices = np.empty((len(queries), k), dtype=int)
    for i in range(len(queries)):
        row = []
        for value in index_object[i]:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                return False
            row.append(int(value))
        if len(set(row)) != k or any(v < 0 or v >= len(points) for v in row):
            return False
        indices[i] = row
    for start in range(0, len(queries), 128):
        stop = min(start + 128, len(queries))
        delta = queries[start:stop, None, :] - points[None, :, :]
        all_distances = np.sum(delta * delta, axis=2)
        exact_indices = np.argpartition(all_distances, k - 1, axis=1)[:, :k]
        exact = np.take_along_axis(all_distances, exact_indices, axis=1)
        exact.sort(axis=1)
        returned = all_distances[np.arange(stop - start)[:, None], indices[start:stop]]
        if not np.allclose(distances[start:stop], returned, rtol=1e-4, atol=1e-4):
            return False
        if not np.allclose(distances[start:stop], exact, rtol=1e-4, atol=1e-4):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
