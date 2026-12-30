"""Self-contained validator for ode_stiff_robertson."""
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

from scipy.integrate import solve_ivp


def _validate(problem, solution):
    result = _array(solution, (3,))
    initial = np.asarray(problem["y0"], dtype=float)
    if not np.all(result >= -1e-12) or not abs(result.sum() - initial.sum()) <= 1e-8:
        return False
    k1, k2, k3 = problem["k"]

    def fun(t, y):
        a, b, c = y
        f0 = -k1 * a + k3 * b * c
        f2 = k2 * b * b
        return [f0, -f0 - f2, f2]

    def jac(t, y):
        a, b, c = y
        return [[-k1, k3*c, k3*b],
                [k1, -2*k2*b-k3*c, -k3*b],
                [0, 2*k2*b, 0]]

    if problem["t0"] == problem["t1"]:
        expected = initial
    else:
        solved = solve_ivp(fun, (problem["t0"], problem["t1"]), initial,
                           method="Radau", jac=jac, rtol=1e-10, atol=1e-12)
        if not solved.success or solved.t[-1] != problem["t1"]:
            return False
        expected = solved.y[:, -1]
    return _near(result, expected, rtol=1e-5, atol=1e-11)


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

