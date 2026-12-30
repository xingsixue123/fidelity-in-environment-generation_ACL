"""Standalone solution validator for ode_stiff_robertson."""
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


from scipy.integrate import solve_ivp


def _validate(problem, solution):
    y = _array(solution, (3,))
    if np.any(y < -1e-10) or abs(y.sum()-np.sum(problem['y0'])) > 1e-6:
        return False
    k1, k2, k3 = problem['k']
    def rhs(t, v):
        a, b, c = v
        f0 = -k1*a + k3*b*c
        f2 = k2*b*b
        return [f0, -f0-f2, f2]
    if problem['t0'] == problem['t1']:
        ref = np.asarray(problem['y0'])
    else:
        sol = solve_ivp(rhs, (problem['t0'], problem['t1']), problem['y0'], method='Radau', rtol=1e-11, atol=1e-9)
        if not sol.success:
            return False
        ref = sol.y[:, -1]
    return _close(y, ref, rtol=1e-5, atol=1e-9)
