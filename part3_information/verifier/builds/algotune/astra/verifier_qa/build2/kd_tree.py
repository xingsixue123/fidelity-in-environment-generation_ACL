"""Standalone solution validator for kd_tree."""
import numpy as np


def _data(value, strings=False, none=False, depth=0):
    """Admit materialized builtin data only, without invoking user protocols."""
    if depth > 64:
        raise ValueError("Nested or cyclic data")
    t = type(value)
    if t is np.ndarray:
        if value.dtype.kind in "biufc" or (strings and value.dtype.kind in "US"):
            return value
        if value.dtype.kind == "O":
            return _data(value.tolist(), strings, none, depth + 1)
        raise ValueError("Unsupported array dtype")
    if t in (list, tuple):
        return [_data(v, strings, none, depth + 1) for v in value]
    if t in (bool, int, float, complex):
        return value
    if isinstance(value, np.generic) and t.__module__ == "numpy" and value.dtype.kind in "biufc":
        return value
    if strings and t is str:
        return value
    if none and value is None:
        return value
    raise ValueError("Not materialized numeric data")


def _array(value, shape=None, *, complex_ok=False, finite=True):
    raw = np.asarray(_data(value, strings=complex_ok))
    if not complex_ok and raw.dtype.kind not in "biuf":
        raise ValueError("Expected real numbers")
    a = np.array(raw, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite answer")
    return a


def _ints(value, shape=None, *, integral_floats=False):
    clean = _data(value)
    allowed = "iuf" if integral_floats else "iu"
    def valid_types(v):
        if type(v) is list:
            return all(valid_types(item) for item in v)
        if type(v) is np.ndarray:
            return v.dtype.kind in allowed or v.size == 0
        if type(v) is int or (integral_floats and type(v) is float):
            return True
        return isinstance(v, np.generic) and v.dtype.kind in allowed
    if not valid_types(clean):
        raise ValueError("Expected integer indices, without booleans")
    a = np.asarray(clean)
    if a.size == 0 and type(value) in (list, tuple):
        a = a.astype(np.int64)
    if a.dtype.kind not in ("iuf" if integral_floats else "iu"):
        raise ValueError("Expected integer indices")
    if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(a < -(2**63)) or np.any(a >= 2**63):
        raise ValueError("Index overflow")
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong index shape")
    return a.astype(np.int64)


def _dict(value):
    if type(value) is not dict or any(type(k) is not str for k in value):
        raise ValueError("Expected a plain string-keyed dictionary")
    return value

from scipy.spatial.distance import cdist


def is_solution(problem, solution) -> bool:
    try:
        P, Q = np.asarray(problem['points'], dtype=float), np.asarray(problem['queries'], dtype=float)
        k = min(problem['k'], len(P))
        s = _dict(solution)
        I = _ints(s['indices'], (len(Q), k))
        D = _array(s['distances'], (len(Q), k))
        if np.any(I < 0) or np.any(I >= len(P)) or np.any(D < 0) or np.any(np.diff(D, axis=1) < -1e-5):
            return False
        if k > 1 and np.any(np.diff(np.sort(I, axis=1), axis=1) == 0):
            return False
        if k == 0:
            return True
        # Bound temporary storage independently of the number of queries.
        batch = max(1, min(256, 2_000_000 // max(1, len(P))))
        for start in range(0, len(Q), batch):
            q, ids, d = Q[start:start+batch], I[start:start+batch], D[start:start+batch]
            actual = np.sum((P[ids] - q[:, None, :])**2, axis=2)
            if not np.allclose(d, actual, rtol=1e-4, atol=1e-4):
                return False
            all_d = cdist(q, P, metric='sqeuclidean')
            exact = np.sort(np.partition(all_d, k-1, axis=1)[:, :k], axis=1)
            if not np.allclose(d, exact, rtol=1e-4, atol=1e-4):
                return False
        return True
    except Exception:
        return False
