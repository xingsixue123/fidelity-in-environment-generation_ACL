"""Self-contained validator for minimum_volume_ellipsoid."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

import cvxpy as cp


def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    points = np.asarray(problem["points"], dtype=float)
    d = points.shape[1]
    if not isinstance(solution["ellipsoid"], dict):
        return False
    x = _array(solution["ellipsoid"]["X"], (d, d))
    y = _array(solution["ellipsoid"]["Y"], (d,))
    claimed = _scalar(solution["objective_value"])
    if not _near(x, x.T, rtol=1e-7, atol=1e-8):
        return False
    symmetric = (x + x.T) / 2
    eig = np.linalg.eigvalsh(symmetric)
    if not np.all(eig > 0):
        return False
    if not np.all(np.linalg.norm(points @ x.T + y, axis=1) <= 1 + 2e-6):
        return False
    actual = -np.log(eig).sum()
    if not abs(actual - claimed) <= 1e-6 * max(1.0, abs(actual)):
        return False
    refx = cp.Variable((d, d), symmetric=True)
    refy = cp.Variable(d)
    optimization = cp.Problem(cp.Minimize(-cp.log_det(refx)),
                              [cp.norm(points @ refx + refy, axis=1) <= 1])
    optimization.solve(solver=cp.CLARABEL, verbose=False)
    return (optimization.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) and
            np.isfinite(optimization.value) and
            abs(actual - optimization.value) <= 1e-5 * max(1.0, abs(optimization.value)))


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

