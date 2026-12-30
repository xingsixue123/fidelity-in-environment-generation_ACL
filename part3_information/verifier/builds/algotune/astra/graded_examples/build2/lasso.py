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


from sklearn.linear_model import Lasso


def _check(problem, solution):
    X = np.asarray(problem['X'])
    y = np.asarray(problem['y'])
    n,d = X.shape
    w = _array(solution, (d,))
    ref = Lasso(alpha=0.1, fit_intercept=False, tol=1e-4).fit(X,y).coef_
    def objective(v):
        r = X @ v-y
        return r @ r / (2*n) + 0.1*np.abs(v).sum()
    # Permit the reference's coordinate-descent stopping error, or a better optimum.
    optimum = objective(ref)
    if objective(w) > optimum + 1e-7 * max(1, optimum):
        return False
    grad = X.T @ (X@w-y)/n
    violation = np.where(w != 0, np.abs(grad+0.1*np.sign(w)), np.maximum(np.abs(grad)-0.1,0))
    rg = X.T @ (X@ref-y)/n
    rv = np.where(ref != 0, np.abs(rg+0.1*np.sign(ref)), np.maximum(np.abs(rg)-0.1,0))
    return np.max(violation,initial=0) <= max(1e-5, 1.1*np.max(rv,initial=0))
