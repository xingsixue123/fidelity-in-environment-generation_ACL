"""Self-contained solution validator; see DECISIONS.md for numerical conventions."""
import numpy as np
from numbers import Number


def _array(value, shape=None, complex_ok=False, finite=True, bool_ok=False):
    if not isinstance(value, (list, tuple, np.ndarray)):
        raise ValueError("Expected an array")
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError("Masked entries")
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("Wrong shape")
    if a.dtype.kind == 'O':
        if any(not isinstance(x, Number) or (isinstance(x, (bool, np.bool_)) and not bool_ok) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in ('biufc' if bool_ok else 'iufc'):
        raise ValueError("Non-numeric array")
    if not complex_ok and np.iscomplexobj(a):
        if np.any(a.imag != 0):
            raise ValueError("Expected real numbers")
        a = a.real
    a = np.asarray(a, dtype=np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite entry")
    return a


def _indices(value, shape):
    a = _array(value, shape)
    if np.any(a != np.floor(a)):
        raise ValueError("Nonintegral index")
    if np.any(np.abs(a) > 2**53):
        raise ValueError("Index out of range")
    return a.astype(np.int64)


def _scalar(value):
    if not isinstance(value, Number) or isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value):
        raise ValueError("Expected real scalar")
    value = float(value)
    if not np.isfinite(value):
        raise ValueError("Nonfinite scalar")
    return value


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
            return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem['matrix'])
    n = len(A)
    f = solution['LU']
    P, L, U = (_array(f[k], (n,n)) for k in ('P', 'L', 'U'))
    # A permutation matrix is stronger than merely an orthogonal matrix.
    Pr = np.rint(P)
    if not np.allclose(P, Pr, rtol=0, atol=1e-8):
        return False
    if np.any((Pr != 0) & (Pr != 1)) or not np.all(Pr.sum(0) == 1) or not np.all(Pr.sum(1) == 1):
        return False
    if not np.allclose(np.diag(L), 1, rtol=0, atol=1e-8):
        return False
    if np.max(np.abs(np.triu(L,1)), initial=0) > 1e-8 or np.max(np.abs(np.tril(U,-1)), initial=0) > 1e-8:
        return False
    error = P @ L @ U-A
    return (np.linalg.norm(error) <= 1e-6*max(np.linalg.norm(A),1e-12)
            and np.max(np.abs(error),initial=0) <= 2e-6*max(1,np.max(np.abs(A),initial=0)))
