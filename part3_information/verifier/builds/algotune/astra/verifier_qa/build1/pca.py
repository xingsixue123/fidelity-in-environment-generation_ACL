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

def _check(problem, solution):
    X = _array(problem['X'])
    k = problem['n_components']
    V = _array(solution)
    if V.shape != (k, X.shape[1]) or not 0 < k <= min(X.shape):
        return False
    if not np.allclose(V @ V.T, np.eye(k), rtol=1e-4, atol=1e-5):
        return False
    X -= X.mean(axis=0)
    _, s, ref = np.linalg.svd(X, full_matrices=X.shape[0] < X.shape[1])
    # The objective permits any orthonormal basis of an optimal subspace,
    # including rotations, row permutations and a choice within tied eigenspaces.
    values = np.zeros(X.shape[1])
    values[:len(s)] = s * s
    cutoff = values[k - 1]
    tie = 1e-10 * max(1, values[0])
    mandatory = values > cutoff + tie
    allowed = values >= cutoff - tie
    projection = V @ ref.T
    if np.any(np.abs(projection[:, ~allowed]) > 1e-5 + 1e-4):
        return False
    if mandatory.any():
        lengths = np.sum(projection[:, mandatory] ** 2, axis=0)
        if not np.allclose(lengths, 1, rtol=1e-4, atol=1e-5):
            return False
    return np.allclose(np.sum(projection[:, allowed] ** 2, axis=1), 1, rtol=1e-4, atol=1e-5)
