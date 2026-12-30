"""Self-contained validator for shortest_path_dijkstra."""
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path
import numpy as np
from numbers import Real


def _real(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        if not all(isinstance(v, Real) for v in a.flat):
            raise ValueError('Non-numeric entry')
    elif a.dtype.kind not in 'biuf':
        raise ValueError('Expected real numbers')
    a = np.asarray(a, dtype=np.float64)
    if shape is not None and a.shape != shape:
        raise ValueError('Wrong shape')
    if finite and not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == 'b':
        raise ValueError('Boolean indices')
    a = _real(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError('Nonintegral index')
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.all(np.abs(a - b) <= atol + rtol * np.abs(b)))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    err = np.linalg.norm(a - b)
    return bool(np.isfinite(err) and err <= atol + rtol * np.linalg.norm(b))


def is_solution(problem, solution) -> bool:
    try:
        shape = tuple(problem['shape'])
        raw = np.asarray(solution['distance_matrix'], dtype=object)
        if raw.shape != shape:
            return False
        values = np.empty(shape)
        for idx in np.ndindex(shape):
            v = raw[idx]
            if v is None:
                values[idx] = np.inf
            elif isinstance(v, Real):
                values[idx] = v
            else:
                return False
        if np.isnan(values).any() or np.isneginf(values).any() or np.any(values < 0):
            return False
        graph = csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=shape)
        expected = shortest_path(graph, method='D', directed=False)
        if not np.array_equal(np.isposinf(values), np.isposinf(expected)):
            return False
        finite = np.isfinite(expected)
        return _close(values[finite], expected[finite], rtol=1e-8, atol=1e-9)
    except Exception:
        return False
