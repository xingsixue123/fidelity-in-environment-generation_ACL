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

from scipy.integrate import solve_ivp


def _check(problem, solution):
    y, y0 = _array(solution), _array(problem['y0'])
    if y.shape != y0.shape or y.shape != (3,) or np.any(y < -1e-10):
        return False
    if abs(y.sum() - y0.sum()) > 5e-6:
        return False
    k1, k2, k3 = problem['k']
    def fun(t, state):
        a, b, c = state
        return np.array([-k1*a + k3*b*c, k1*a - k2*b*b - k3*b*c, k2*b*b])
    span = [float(problem['t0']), float(problem['t1'])]
    a = solve_ivp(fun, span, y0, method='Radau', rtol=1e-11, atol=1e-9)
    b = solve_ivp(fun, span, y0, method='BDF', rtol=5e-10, atol=1e-9)
    if not a.success or not b.success:
        return False
    ra, rb = a.y[:, -1], b.y[:, -1]
    tight = np.allclose(ra, rb, rtol=5e-6, atol=5e-9)
    rt, at = (3e-6, 3e-9) if tight else (1e-5, 1e-8)
    return np.allclose(y, ra, rtol=rt, atol=at) and np.allclose(y, rb, rtol=rt, atol=at)
