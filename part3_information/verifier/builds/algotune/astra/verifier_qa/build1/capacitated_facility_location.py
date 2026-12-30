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

import cvxpy as cp


def _check(problem, solution):
    if 'objective_value' not in solution:
        return False
    fixed, capacities, demands, costs = (_array(problem[k]) for k in ('fixed_costs', 'capacities', 'demands', 'transportation_costs'))
    opened = _array(solution['facility_status']).astype(bool)
    assigned = _array(solution['assignments'])
    n, m = len(fixed), len(demands)
    if opened.shape != (n,) or assigned.shape != (n, m):
        return False
    assigned = np.rint(assigned)
    if not np.all((assigned == 0) | (assigned == 1)):
        return False
    if not np.all(assigned.sum(axis=0) == 1) or np.any(assigned > opened[:, None]):
        return False
    if np.any(assigned @ demands > capacities * opened + 1e-6):
        return False
    value = fixed @ opened + np.sum(costs * assigned)
    if not np.isfinite(value):
        return False
    y, x = cp.Variable(n, boolean=True), cp.Variable((n, m), boolean=True)
    model = cp.Problem(cp.Minimize(fixed @ y + cp.sum(cp.multiply(costs, x))),
                       [cp.sum(x, axis=0) == 1, x @ demands <= cp.multiply(capacities, y),
                        x <= cp.reshape(y, (n, 1), order='C') @ np.ones((1, m))])
    model.solve(solver=cp.HIGHS, verbose=False)
    return (model.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) and np.isfinite(model.value)
            and value <= 1.01 * model.value + 1e-6)
