"""Standalone solution validator for capacitated_facility_location."""
import numpy as np
from numbers import Number


def _array(value, shape=None, *, complex_ok=False, finite=True, boolean=False, strings=False):
    a = np.asarray(value)
    if a.dtype.kind == "O" and any(isinstance(x, (list, tuple, np.ndarray)) for x in a.flat):
        a = np.asarray(a.tolist())
    if shape is not None and a.shape != shape:
        if a.shape == (0,) and 0 in shape:
            a = a.reshape(shape)
        else:
            raise ValueError("Wrong shape")
    kinds = "iuf" + ("b" if boolean else "") + ("c" if complex_ok else "")
    if a.dtype.kind == "O":
        if not all((strings and isinstance(x, (str, np.str_))) or
                   (isinstance(x, Number) and (boolean or not isinstance(x, (bool, np.bool_)))
                    and (complex_ok or not isinstance(x, (complex, np.complexfloating)))) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in kinds and not (strings and a.dtype.kind in "US"):
        raise ValueError("Non-numeric array")
    a = a.astype(np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def _indices(value, shape, upper):
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(a < 0) or np.any(a >= upper):
        raise ValueError("Invalid index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))


def is_solution(problem, solution) -> bool:
    """Validate a candidate without propagating malformed-output exceptions."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


import cvxpy as cp


def _validate(problem, solution):
    f, cap, d, costs = (_array(problem[k]) for k in ('fixed_costs', 'capacities', 'demands', 'transportation_costs'))
    n, m = len(f), len(d)
    y = _array(solution['facility_status'], (n,), boolean=True)
    x = _array(solution['assignments'], (n, m), boolean=True)
    val = float(_array(solution['objective_value'], ()))
    for a in (x, y):
        if np.any(np.minimum(abs(a), abs(a-1)) > 1e-6):
            return False
    x, y = np.rint(x), np.rint(y)
    if not np.all(x.sum(axis=0) == 1) or np.any(x > y[:, None]) or np.any(x @ d > cap*y + 1e-7):
        return False
    actual = f @ y + np.sum(costs*x)
    if abs(val-actual) > 1e-6*max(1., abs(actual)):
        return False
    Y = cp.Variable(n, boolean=True)
    X = cp.Variable((n, m), boolean=True)
    opt = cp.Problem(cp.Minimize(f @ Y + cp.sum(cp.multiply(costs, X))),
                     [cp.sum(X, axis=0) == 1, X @ d <= cp.multiply(cap, Y), X <= cp.reshape(Y, (n, 1), order='C')])
    opt.solve(solver=cp.HIGHS, verbose=False, highs_options={'parallel': 'off', 'random_seed': 0, 'mip_rel_gap': 1e-8})
    return opt.status in ('optimal', 'optimal_inaccurate') and actual <= opt.value + 1e-6*max(1., abs(opt.value))
