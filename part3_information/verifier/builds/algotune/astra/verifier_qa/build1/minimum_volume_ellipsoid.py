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
    points = _array(problem['points'])
    n, d = points.shape
    X, Y = (_array(solution['ellipsoid'][k]) for k in ('X', 'Y'))
    objective = _array(solution['objective_value'])
    if X.shape != (d, d) or Y.shape != (d,) or objective.shape != ():
        return False
    objective = float(objective)
    if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
        return False
    if np.min(np.linalg.eigvalsh((X + X.T) / 2)) < -1e-8:
        return False
    sign, logdet = np.linalg.slogdet(X)
    if sign <= 0 or not np.isfinite(logdet) or not np.isclose(objective, -logdet, rtol=1e-5, atol=1e-8):
        return False
    if np.any(np.linalg.norm(points @ X.T + Y, axis=1) > 1 + 1e-8):
        return False
    refX, refY = cp.Variable((d, d), symmetric=True), cp.Variable(d)
    model = cp.Problem(cp.Minimize(-cp.log_det(refX)), [cp.SOC(1, refX @ point + refY) for point in points])
    model.solve(solver=cp.CLARABEL, verbose=False)
    return (model.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) and np.isfinite(model.value)
            and abs(objective - model.value) <= 0.01 * abs(model.value) + 1e-8)
