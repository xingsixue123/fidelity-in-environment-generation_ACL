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


import cvxpy as cp


def _check(problem, solution):
    P = np.asarray(problem['points'])
    n,d = P.shape
    X = _array(solution['ellipsoid']['X'],(d,d))
    Y = _array(solution['ellipsoid']['Y'],(d,))
    obj = _scalar(solution['objective_value'])
    if not np.allclose(X,X.T,rtol=1e-7,atol=1e-8) or np.linalg.eigvalsh((X+X.T)/2).min()<=0:
        return False
    if np.max(np.linalg.norm(P@X.T+Y,axis=1)) > 1+1e-6:
        return False
    cost = -np.linalg.slogdet(X)[1]
    if abs(obj-cost)>1e-6*max(1,abs(cost)):
        return False
    R = cp.Variable((d,d),symmetric=True)
    z = cp.Variable(d)
    opt = cp.Problem(cp.Minimize(-cp.log_det(R)),[cp.SOC(1,R@p+z) for p in P])
    opt.solve(solver=cp.CLARABEL,verbose=False)
    return opt.status in (cp.OPTIMAL,cp.OPTIMAL_INACCURATE) and abs(cost-opt.value)<=1e-5*max(1,abs(opt.value))
