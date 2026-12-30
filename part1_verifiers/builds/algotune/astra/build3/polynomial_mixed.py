"""Self-contained validator for polynomial_mixed."""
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

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching


def _validate(problem, solution):
    coefficients = np.asarray(problem, dtype=float)
    expected = np.asarray(np.roots(coefficients), dtype=np.complex128)
    roots = _array(solution, (len(expected),), complex_ok=True)
    if len(roots) > 1:
        scale = np.maximum(1.0, np.maximum(np.abs(roots[:-1]), np.abs(roots[1:])))
        real_step = roots[1:].real - roots[:-1].real
        if np.any(real_step > 1e-6 * scale):
            return False
        tied = np.abs(real_step) <= 1e-10 * scale
        if np.any(tied & (roots[1:].imag - roots[:-1].imag > 1e-6 * scale)):
            return False
    if len(roots) == 0:
        return True
    close = np.abs(roots[:, None] - expected[None, :]) <= 1e-8 + 1e-6 * np.abs(expected[None, :])
    # A bijection, not independent nearest-root checks, preserves multiplicities.
    matching = maximum_bipartite_matching(csr_matrix(close), perm_type="column")
    return np.all(matching >= 0)


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

