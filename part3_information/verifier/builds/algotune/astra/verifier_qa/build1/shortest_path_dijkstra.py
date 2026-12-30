"""Standalone validator; see DECISIONS.md for the acceptance policy."""
import numpy as np

_NUMERIC_TYPES = tuple(np.dtype(code).type for code in (
    'bool', 'int8', 'int16', 'int32', 'int64', 'uint8', 'uint16', 'uint32',
    'uint64', 'float16', 'float32', 'float64', 'longdouble',
    'complex64', 'complex128', 'clongdouble'))


def _plain(value, active=None):
    """Permit materialized data only; never call user conversion protocols."""
    t = type(value)
    if any(t is cls for cls in (int, float, complex, bool, str, bytes, type(None), np.str_)):
        return True
    if any(t is cls for cls in _NUMERIC_TYPES):
        return True
    if t is np.ndarray and value.dtype.kind in "biufcUS":
        return True
    if not any(t is cls for cls in (list, tuple, dict, np.ndarray)):
        return False
    if active is None:
        active = set()
    if id(value) in active or len(active) > 64:
        return False
    active.add(id(value))
    try:
        if t is dict:
            return all(type(k) is str and _plain(v, active) for k, v in value.items())
        if t is np.ndarray:
            return value.dtype.kind == "O" and all(_plain(v, active) for v in value.flat)
        return all(_plain(v, active) for v in value)
    finally:
        active.remove(id(value))


def _array(value, complex_ok=False, finite=True):
    a = np.asarray(value)
    allowed = "biufcUS" if complex_ok else "biuf"
    if a.dtype.kind == "O":
        for v in a.flat:
            if type(v) in (int, float, bool) or (complex_ok and type(v) in (complex, str)):
                continue
            if type(v).__module__ == "numpy" and isinstance(v, (np.number, np.bool_)):
                if complex_ok or not np.iscomplexobj(v):
                    continue
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in allowed:
        raise ValueError("Invalid numeric dtype")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution):
            return False
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path


def _check(problem, solution):
    value = solution['distance_matrix']
    try:
        graph = csr_matrix((problem['data'], problem['indices'], problem['indptr']), shape=problem['shape'])
        ref = shortest_path(graph, method='D', directed=False)
    except Exception:
        return type(value) is list and len(value) == 0
    raw = np.array(value, dtype=object, copy=True)
    if raw.shape != ref.shape:
        return False
    # None is the documented alternate spelling of positive infinity.
    for index in np.ndindex(raw.shape):
        if raw[index] is None:
            raw[index] = float('inf')
    answer = _array(raw, finite=False)
    if np.any(np.isnan(answer)) or np.any(np.isneginf(answer)):
        return False
    mask = np.isfinite(ref)
    return (np.array_equal(np.isposinf(answer), np.isposinf(ref))
            and np.allclose(answer[mask], ref[mask], rtol=1e-5, atol=1e-8))
