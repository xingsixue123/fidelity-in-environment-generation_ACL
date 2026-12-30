"""Deterministic solution validation; malformed submissions return False."""
import numpy as np


def _real(value, shape=None):
    a = np.asarray(value)
    if shape is not None and a.shape == (0,) and np.prod(shape) == 0:
        a = a.reshape(shape)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, float, np.integer, np.floating)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf" or (shape is not None and a.shape != shape):
        raise ValueError("Expected a real numeric array of the required shape")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite values")
    return a


def _ints(value, shape=None):
    if isinstance(value, (list, tuple)):
        if any(isinstance(x, (bool, np.bool_)) for x in np.asarray(value, dtype=object).flat):
            raise ValueError("Boolean indices are not integers")
    a = np.asarray(value)
    if a.dtype.kind == 'O' and all(isinstance(x, (int, np.integer)) and
                                     not isinstance(x, (bool, np.bool_)) for x in a.flat):
        a = a.astype(np.int64)
    if a.size == 0:
        a = a.astype(np.int64)
    if a.dtype.kind not in "iu" or (shape is not None and a.shape != shape):
        raise ValueError("Expected integer indices of the required shape")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        return False
    scale = max(1.0, float(np.max(np.abs(a), initial=0)), float(np.max(np.abs(b), initial=0)))
    return bool(np.linalg.norm(a / scale - b / scale) <=
                atol / scale + rtol * np.linalg.norm(b / scale))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except BaseException:
        return False


import cvxpy as cp


def _check(problem, solution):
    f, cap, d, c = (_real(problem[k]) for k in ('fixed_costs', 'capacities', 'demands', 'transportation_costs'))
    n, m = len(f), len(d)
    raw_y = np.asarray(solution['facility_status'])
    if raw_y.dtype.kind not in 'biuf' or raw_y.shape != (n,):
        return False
    y = raw_y.astype(float)
    x = _real(solution['assignments'], (n, m))
    obj = _real(solution['objective_value'], ()).item()
    if not np.all(np.isfinite(y)):
        return False
    if any(np.any(np.minimum(abs(a), abs(a-1)) > 1e-6) for a in (x, y)):
        return False
    x, y = np.rint(x), np.rint(y)
    if np.any(x.sum(0) != 1) or np.any(x > y[:, None]) or np.any(x @ d > cap * y + 1e-6):
        return False
    actual = float(f @ y + np.sum(c * x))
    if not np.isclose(obj, actual, rtol=1e-7, atol=1e-6):
        return False
    vy = cp.Variable(n, boolean=True)
    vx = cp.Variable((n, m), boolean=True)
    model = cp.Problem(cp.Minimize(f @ vy + cp.sum(cp.multiply(c, vx))),
                       [cp.sum(vx, axis=0) == 1, vx @ d <= cp.multiply(cap, vy), vx <= cp.reshape(vy, (n, 1), order='C')])
    model.solve(solver=cp.HIGHS, verbose=False, highs_options={'parallel': 'off', 'random_seed': 0, 'mip_rel_gap': 1e-9})
    return model.status == cp.OPTIMAL and actual <= model.value + 1e-6 * max(1, abs(model.value))
