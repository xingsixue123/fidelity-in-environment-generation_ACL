"""Standalone solution validator for minimum_volume_ellipsoid."""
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
    P = _array(problem['points'])
    n, d = P.shape
    X = _array(solution['ellipsoid']['X'], (d, d))
    Y = _array(solution['ellipsoid']['Y'], (d,))
    value = float(_array(solution['objective_value'], ()))
    if not _close(X, X.T, rtol=1e-7, atol=1e-8) or np.linalg.eigvalsh(X).min() <= 0:
        return False
    if np.any(np.linalg.norm(P @ X.T + Y, axis=1) > 1 + 1e-6):
        return False
    actual = -np.linalg.slogdet(X)[1]
    if abs(value-actual) > 1e-6*max(1., abs(actual)):
        return False
    R = cp.Variable((d, d), symmetric=True)
    b = cp.Variable(d)
    opt = cp.Problem(cp.Minimize(-cp.log_det(R)), [cp.SOC(1., R @ p + b) for p in P])
    opt.solve(solver=cp.CLARABEL, verbose=False)
    return opt.status in ('optimal', 'optimal_inaccurate') and actual <= opt.value + 1e-5*max(1., abs(opt.value))
