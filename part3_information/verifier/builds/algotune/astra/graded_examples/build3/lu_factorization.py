"""Standalone solution validator for lu_factorization."""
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


def _validate(problem, solution):
    A = _array(problem['matrix'])
    n = len(A)
    s = solution['LU']
    P, L, U = (_array(s[k], (n, n)) for k in ('P', 'L', 'U'))
    R = np.rint(P)
    if not _close(P, R, rtol=0, atol=1e-8) or not np.all((R == 0) | (R == 1)):
        return False
    if not np.all(R.sum(0) == 1) or not np.all(R.sum(1) == 1):
        return False
    return (_close(np.triu(L, 1), np.zeros_like(L), atol=1e-8)
            and _close(np.diag(L), np.ones(n), atol=1e-8)
            and _close(np.tril(U, -1), np.zeros_like(U), atol=1e-8)
            and _close(R @ L @ U, A, rtol=1e-6, atol=1e-7))
