"""Standalone solution validator for polynomial_mixed."""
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


from scipy.optimize import linear_sum_assignment
from sklearn.utils.parallel import _get_threadpool_controller


def _validate(problem, solution):
    coeff = _array(problem, complex_ok=True)
    # Match the reference's single-threaded companion eigensolve, through sklearn.
    with _get_threadpool_controller().limit(limits=1):
        ref = np.roots(coeff.real if np.all(coeff.imag == 0) else coeff)
    z = _array(solution, (len(ref),), complex_ok=True)
    # Enforce the specified lexicographic order, allowing roundoff on ties.
    for a, b in zip(z[:-1], z[1:]):
        tol = 1e-8 + 1e-6 * max(abs(a), abs(b))
        if b.real > a.real + tol or (abs(a.real-b.real) <= 1e-12 and b.imag > a.imag + tol):
            return False
    if not len(z):
        return True
    distance = abs(z[:, None] - ref[None, :])
    allowed = 1e-8 + 1e-6 * abs(ref)[None, :]
    # A bijection checks multiplicity; individual small residuals do not.
    rows, cols = linear_sum_assignment((distance > allowed).astype(int))
    return np.all(distance[rows, cols] <= allowed[0, cols])
