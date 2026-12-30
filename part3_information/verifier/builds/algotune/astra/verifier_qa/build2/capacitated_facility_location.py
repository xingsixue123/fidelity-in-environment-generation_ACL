"""Standalone solution validator for capacitated_facility_location."""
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

import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        f = np.asarray(problem['fixed_costs'], dtype=float)
        cap = np.asarray(problem['capacities'], dtype=float)
        d = np.asarray(problem['demands'], dtype=float)
        c = np.asarray(problem['transportation_costs'], dtype=float)
        s = _dict(solution)
        if 'objective_value' not in s:
            return False
        opened = _array(s['facility_status'], f.shape).astype(bool)
        assignments = np.clip(np.rint(_array(s['assignments'], c.shape)), 0, 1)
        if not np.all(assignments.sum(axis=0) == 1) or np.any(assignments > opened[:, None]):
            return False
        if np.any(assignments @ d > cap * opened + 1e-6):
            return False
        cost = f @ opened + np.sum(c * assignments)
        y = cp.Variable(len(f), boolean=True)
        x = cp.Variable(c.shape, boolean=True)
        constraints = [cp.sum(x, axis=0) == 1, x @ d <= cp.multiply(cap, y), x <= cp.reshape(y, (len(f), 1), order='C')]
        model = cp.Problem(cp.Minimize(f @ y + cp.sum(cp.multiply(c, x))), constraints)
        model.solve(solver=cp.HIGHS, verbose=False)
        return bool(model.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE)
                    and np.isfinite(model.value) and np.isfinite(cost)
                    and cost <= 1.01 * model.value + 1e-6)
    except Exception:
        return False
