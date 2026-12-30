"""Deterministic solution validation; malformed submissions return False."""
import numpy as np


def _real(value, shape=None):
    a = np.asarray(value)
    if shape is not None and a.shape == (0,) and np.prod(shape) == 0:
        a = a.reshape(shape)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, float, np.integer, np.floating)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf" or (shape is not None and a.shape != shape):
        raise ValueError("Expected a real numeric array of the required shape")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite values")
    return a


def _ints(value, shape=None):
    if isinstance(value, (list, tuple)):
        if any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
            raise ValueError("Boolean indices are not integers")
    a = np.asarray(value)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, np.integer)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.int64)
    if a.size == 0:
        a = a.astype(np.int64)
    if a.dtype.kind not in "iu" or (shape is not None and a.shape != shape):
        raise ValueError("Expected integer indices of the required shape")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return False
    scale = max(1.0, float(np.max(np.abs(a), initial=0)), float(np.max(np.abs(b), initial=0)))
    return bool(np.linalg.norm(a / scale - b / scale) <=
                atol / scale + rtol * np.linalg.norm(b / scale))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except BaseException:
        return False


import faiss


def _check(problem, solution):
    P = _real(problem['points'])
    Q = _real(problem['queries'])
    k = min(problem['k'], len(P))
    index = faiss.IndexFlatL2(P.shape[1])
    index.add(P.astype(np.float32))
    def check_queries(queries, ikey, dkey):
        ids = _ints(solution[ikey], (len(queries), k))
        distances = _real(solution[dkey], ids.shape)
        if np.any(ids < 0) or np.any(ids >= len(P)) or np.any(distances < 0):
            return False
        if k > 1 and np.any(np.diff(np.sort(ids, axis=1), axis=1) == 0):
            return False
        actual = np.sum((queries[:, None, :] - P[ids]) ** 2, axis=2)
        nearest, _ = index.search(queries.astype(np.float32), k)
        if not np.allclose(actual, nearest, rtol=2e-5, atol=2e-6):
            return False
        # Both the documented Euclidean distances and reference squared distances.
        return (np.allclose(distances, actual, rtol=2e-5, atol=2e-6) or
                np.allclose(distances, np.sqrt(actual), rtol=2e-5, atol=2e-6))
    if not check_queries(Q, 'indices', 'distances'):
        return False
    if 'boundary_indices' in solution or 'boundary_distances' in solution:
        bq = np.tile(np.array([np.zeros(P.shape[1]), np.ones(P.shape[1])]), (P.shape[1], 1))
        return check_queries(bq, 'boundary_indices', 'boundary_distances')
    return True
