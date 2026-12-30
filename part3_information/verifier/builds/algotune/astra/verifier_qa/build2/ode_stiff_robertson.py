"""Standalone solution validator for ode_stiff_robertson."""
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

from scipy.integrate import solve_ivp


def is_solution(problem, solution) -> bool:
    try:
        y0 = np.asarray(problem['y0'], dtype=float)
        y = _array(solution, y0.shape)
        if np.any(y < -1e-10) or abs(y.sum() - y0.sum()) > 5e-6:
            return False
        k1, k2, k3 = problem['k']
        def rhs(t, state):
            a, b, c = state
            return [-k1*a + k3*b*c, k1*a - k2*b*b - k3*b*c, k2*b*b]
        span = (problem['t0'], problem['t1'])
        a = solve_ivp(rhs, span, y0, method='Radau', rtol=1e-11, atol=1e-9)
        b = solve_ivp(rhs, span, y0, method='BDF', rtol=5e-10, atol=1e-9)
        if not a.success or not b.success:
            return False
        a, b = a.y[:, -1], b.y[:, -1]
        if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
            return False
        rtol, atol = (3e-6, 3e-9) if np.allclose(a, b, rtol=5e-6, atol=5e-9) else (1e-5, 1e-8)
        return bool(np.allclose(y, a, rtol=rtol, atol=atol) and np.allclose(y, b, rtol=rtol, atol=atol))
    except Exception:
        return False
