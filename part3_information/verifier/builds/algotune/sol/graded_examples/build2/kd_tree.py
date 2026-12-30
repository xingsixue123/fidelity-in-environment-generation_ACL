import numpy as np
import faiss


def _check(points, queries, k, ids, distances):
    n, d = points.shape
    ids = np.asarray(ids)
    distances = np.asarray(distances, dtype=float)
    if ids.shape != (len(queries), k) or distances.shape != ids.shape:
        return False
    if not np.issubdtype(ids.dtype, np.integer) or not np.isfinite(distances).all():
        return False
    if np.any(ids < 0) or np.any(ids >= n) or np.any(np.diff(distances, axis=1) < -1e-5):
        return False
    if any(len(set(row)) != k for row in ids.tolist()):
        return False
    index = faiss.IndexFlatL2(d)
    index.add(points)
    near, _ = index.search(queries, k)
    actual = np.sum((queries[:, None, :] - points[ids]) ** 2, axis=2)
    good = np.allclose(distances, actual, rtol=2e-5, atol=2e-5) or np.allclose(distances, np.sqrt(actual), rtol=2e-5, atol=2e-5)
    return bool(good and np.all(actual <= near[:, [-1]] + 2e-4 * np.maximum(1, near[:, [-1]])))


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=np.float32)
        queries = np.asarray(problem['queries'], dtype=np.float32)
        k = min(int(problem['k']), len(points))
        if not _check(points, queries, k, solution['indices'], solution['distances']):
            return False
        if problem.get('distribution') == 'hypercube_shell':
            d = points.shape[1]
            bqs = []
            for j in range(d):
                a = np.zeros(d, dtype=np.float32); a[j] = 0
                b = np.ones(d, dtype=np.float32); b[j] = 1
                bqs.extend((a, b))
            return _check(points, np.asarray(bqs), k, solution['boundary_indices'], solution['boundary_distances'])
        return True
    except Exception:
        return False
