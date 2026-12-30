"""Self-contained validator for shortest_path_dijkstra."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra


def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    shape = tuple(problem["shape"])
    raw = np.asarray(solution["distance_matrix"], dtype=object)
    if raw.shape != shape:
        return False
    parsed = np.array([np.inf if item is None else item for item in raw.flat], dtype=object).reshape(shape)
    distances = _array(parsed, shape, finite=False)
    if np.any(np.isnan(distances)) or np.any(np.isneginf(distances)) or np.any(distances < 0):
        return False
    graph = csr_matrix((problem["data"], problem["indices"], problem["indptr"]), shape=shape)
    expected = dijkstra(graph, directed=False)
    return _near(distances, expected, rtol=1e-7, atol=1e-8)


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

