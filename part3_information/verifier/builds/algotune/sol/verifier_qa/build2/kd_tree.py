import numpy as np


def _check(points, queries, indices, distances, k):
    if indices.shape != (len(queries), k) or distances.shape != indices.shape:
        return False
    if not np.issubdtype(indices.dtype, np.integer) or np.any(indices < 0) or np.any(indices >= len(points)):
        return False
    if not np.isfinite(distances).all() or np.any(distances < 0) or np.any(np.diff(distances, axis=1) < -1e-5):
        return False
    for q, ids, ds in zip(queries, indices, distances):
        if len(set(ids.tolist())) != k:
            return False
        all_d = np.sum((points-q)**2, axis=1)
        exact = np.sort(all_d)[:k]
        if not np.allclose(ds, all_d[ids], rtol=1e-4, atol=1e-4) or not np.allclose(ds, exact, rtol=1e-4, atol=1e-4):
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        queries = np.asarray(problem['queries'], dtype=float)
        k = min(int(problem['k']), len(points))
        ids = np.asarray(solution['indices'])
        ds = np.asarray(solution['distances'], dtype=float)
        if not _check(points, queries, ids, ds, k):
            return False
        if problem.get('distribution') == 'hypercube_shell':
            dim = points.shape[1]
            bqs = []
            for d in range(dim):
                q0 = np.zeros(dim); q1 = np.ones(dim)
                q1[d] = 1.0
                bqs.extend((q0, q1))
            return _check(points, np.asarray(bqs), np.asarray(solution['boundary_indices']), np.asarray(solution['boundary_distances'], dtype=float), k)
        return True
    except Exception:
        return False
