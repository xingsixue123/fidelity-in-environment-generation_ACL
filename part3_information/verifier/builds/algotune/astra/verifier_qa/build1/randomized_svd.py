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
    A = _array(problem['matrix'])
    n, m = A.shape
    k = problem['n_components']
    U, S, V = (_array(solution[key]) for key in ('U', 'S', 'V'))
    if U.shape != (n, k) or V.shape != (m, k) or S.shape != (k,):
        return False
    if not 0 < k <= min(n, m) or np.any(S < 0) or np.any(np.diff(S) > 0):
        return False
    if not np.allclose(U.T @ U, np.eye(k), rtol=0, atol=1e-5):
        return False
    if not np.allclose(V.T @ V, np.eye(k), rtol=0, atol=1e-5):
        return False
    tol = 0.5 * {'ill_conditioned': 2, 'sparse': 1.5, 'low_rank': 0.8}.get(problem.get('matrix_type'), 1)
    tol *= (1 + max(n, m) / 2000) * (1 + 2 * (1 - k / min(n, m)))
    tol = min(0.9, tol)
    error = np.linalg.norm(A - (U * S) @ V.T, 'fro') / max(1, np.linalg.norm(A, 'fro'))
    return np.isfinite(error) and error <= tol
