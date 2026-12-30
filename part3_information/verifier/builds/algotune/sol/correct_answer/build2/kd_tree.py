import numpy as np
from scipy.spatial.distance import cdist


def _check(points, queries, indices, distances, k):
    ids = np.asarray(indices)
    ds = np.asarray(distances, dtype=float)
    if ids.shape != (len(queries), k) or ds.shape != ids.shape:
        return False
    if ids.dtype.kind not in 'iu':
        if ids.dtype.kind != 'O' or not all(isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_)) for v in ids.flat):
            return False
        ids = ids.astype(int)
    if np.any(ids < 0) or np.any(ids >= len(points)) or not np.isfinite(ds).all():
        return False
    if np.any(np.sort(ids, axis=1)[:, 1:] == np.sort(ids, axis=1)[:, :-1]):
        return False
    true = cdist(queries, points)
    given = np.take_along_axis(true, ids, axis=1)
    # The prose specifies Euclidean distance; the faiss reference reports
    # squared Euclidean distance. Accept either convention consistently.
    euclidean = np.allclose(ds, given, atol=1e-4, rtol=1e-4)
    squared = np.allclose(ds, given ** 2, atol=1e-4, rtol=1e-4)
    threshold = np.partition(true, k - 1, axis=1)[:, k - 1]
    return bool((euclidean or squared) and np.all(np.diff(ds, axis=1) >= -1e-4)
                and np.all(given <= threshold[:, None] + 1e-4))


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        queries = np.asarray(problem['queries'], dtype=float)
        k = min(int(problem['k']), len(points))
        if not _check(points, queries, solution['indices'], solution['distances'], k):
            return False
        if 'boundary_indices' in solution or 'boundary_distances' in solution:
            dim = points.shape[1]
            boundary = []
            for d in range(dim):
                low = np.zeros(dim)
                high = np.ones(dim)
                high[d] = 1
                boundary.extend((low, high))
            if not _check(points, np.asarray(boundary), solution['boundary_indices'],
                          solution['boundary_distances'], k):
                return False
        return True
    except BaseException:
        return False
