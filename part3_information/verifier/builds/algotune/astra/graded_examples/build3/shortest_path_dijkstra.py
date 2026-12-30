"""Standalone solution validator for shortest_path_dijkstra."""
import numpy as np
from numbers import Number


def _array(value, shape=None, *, complex_ok=False, finite=True, boolean=False, strings=False):
    a = np.asarray(value)
    if a.dtype.kind == "O" and any(isinstance(x, (list, tuple, np.ndarray)) for x in a.flat):
        a = np.asarray(a.tolist())
    if shape is not None and a.shape != shape:
        if a.shape == (0,) and 0 in shape:
            a = a.reshape(shape)
        else:
            raise ValueError("Wrong shape")
    kinds = "iuf" + ("b" if boolean else "") + ("c" if complex_ok else "")
    if a.dtype.kind == "O":
        if not all((strings and isinstance(x, (str, np.str_))) or
                   (isinstance(x, Number) and (boolean or not isinstance(x, (bool, np.bool_)))
                    and (complex_ok or not isinstance(x, (complex, np.complexfloating)))) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in kinds and not (strings and a.dtype.kind in "US"):
        raise ValueError("Non-numeric array")
    a = a.astype(np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def _indices(value, shape, upper):
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(a < 0) or np.any(a >= upper):
        raise ValueError("Invalid index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))


def is_solution(problem, solution) -> bool:
    """Validate a candidate without propagating malformed-output exceptions."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def _validate(problem, solution):
    raw = solution['distance_matrix']
    n = problem['shape'][0]
    # The owner explicitly rejects rows converted to ndarrays.
    if not isinstance(raw, list) or len(raw) != n or not all(isinstance(row, list) and len(row) == n for row in raw):
        return False
    vals = [[np.inf if x is None else x for x in row] for row in raw]
    D = _array(vals, (n, n), finite=False)
    if np.any(np.isnan(D)) or np.any(np.isneginf(D)):
        return False
    G = csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=problem['shape'])
    ref = shortest_path(G, directed=False, method='D')
    if not np.array_equal(np.isposinf(D), np.isposinf(ref)):
        return False
    mask = np.isfinite(ref)
    return _close(D[mask], ref[mask], rtol=1e-7, atol=1e-8)
