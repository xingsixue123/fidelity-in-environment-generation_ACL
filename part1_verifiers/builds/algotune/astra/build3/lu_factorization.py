"""Self-contained validator for lu_factorization."""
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

def _validate(problem, solution):
    if not isinstance(solution, dict):
        return False
    a = np.asarray(problem["matrix"], dtype=float)
    n = len(a)
    factors = solution["LU"]
    if not isinstance(factors, dict):
        return False
    p = _array(factors["P"], (n, n), boolean=True)
    l = _array(factors["L"], (n, n))
    u = _array(factors["U"], (n, n))
    rounded = np.rint(p)
    if not (np.all((rounded == 0) | (rounded == 1)) and
            _near(p, rounded, rtol=0, atol=1e-8) and
            np.all(rounded.sum(axis=0) == 1) and np.all(rounded.sum(axis=1) == 1)):
        return False
    if not (_near(np.diag(l), np.ones(n), rtol=0, atol=1e-7) and
            np.all(np.abs(np.triu(l, 1)) <= 1e-8) and
            np.all(np.abs(np.tril(u, -1)) <= 1e-8)):
        return False
    # Use the verified permutation, so near-zero entries cannot amplify huge factors.
    error = l[np.argmax(rounded, axis=1)] @ u - a
    return (np.linalg.norm(error) <= 1e-6 * max(1.0, np.linalg.norm(a)) and
            np.max(np.abs(error), initial=0) <= 5e-6 * max(1.0, np.max(np.abs(a), initial=0)))


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

