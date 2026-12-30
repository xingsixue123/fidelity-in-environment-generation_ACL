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

from sklearn.cluster import KMeans


def _check(problem, solution):
    X = _array(problem['X'])
    k = problem['k']
    labels = _integer_array(solution)
    if labels.shape != (len(X),) or labels.dtype.kind not in 'iu':
        return False
    if np.any(labels < 0) or np.any(labels >= k):
        return False
    def cost(ids):
        total = 0.0
        for label in np.unique(ids):
            cluster = X[ids == label]
            total += np.sum((cluster - cluster.mean(axis=0)) ** 2)
        return total
    objective = cost(labels)
    if not np.isfinite(objective):
        return False
    try:
        ref = KMeans(n_clusters=k).fit(X).labels_
    except Exception:
        ref = np.zeros(len(X), dtype=int)
    return 0.95 * objective <= cost(ref) + 1e-5


def _integer_array(value):
    # Check before NumPy coercion can turn mixed booleans/floats into integers.
    def integral(v):
        t = type(v)
        if t is int or any(t is cls for cls in _NUMERIC_TYPES if np.dtype(cls).kind in 'iu'):
            return True
        if t is np.ndarray:
            return v.dtype.kind in 'iu' or (v.dtype.kind == 'O' and all(integral(x) for x in v.flat))
        if t is list or t is tuple:
            return all(integral(x) for x in v)
        return False
    if not integral(value):
        raise ValueError('Integer indices required')
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        a = np.array(a, dtype=np.int64)
    return a
