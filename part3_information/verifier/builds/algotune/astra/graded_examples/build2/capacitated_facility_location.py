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
    f = np.asarray(problem['fixed_costs'])
    cap = np.asarray(problem['capacities'])
    d = np.asarray(problem['demands'])
    c = np.asarray(problem['transportation_costs'])
    n,m = c.shape
    y = _array(solution['facility_status'],(n,),bool_ok=True)
    x = _array(solution['assignments'],(n,m),bool_ok=True)
    obj = _scalar(solution['objective_value'])
    if np.any(np.abs(y-np.rint(y))>1e-6) or np.any(y < -1e-6) or np.any(y > 1+1e-6):
        return False
    if np.any(np.abs(x-np.rint(x))>1e-6) or np.any(x < -1e-6) or np.any(x > 1+1e-6):
        return False
    y,x = np.rint(y),np.rint(x)
    if np.any(x.sum(axis=0)!=1) or np.any(x>y[:,None]) or np.any(x@d > cap*y+1e-6):
        return False
    cost = f@y+np.sum(c*x)
    if abs(obj-cost) > 1e-6*max(1,abs(cost)):
        return False
    Y = cp.Variable(n,boolean=True)
    X = cp.Variable((n,m),boolean=True)
    opt = cp.Problem(cp.Minimize(f@Y+cp.sum(cp.multiply(c,X))),
                     [cp.sum(X,axis=0)==1, X@d<=cp.multiply(cap,Y), X<=cp.reshape(Y,(n,1),order='C')])
    opt.solve(solver=cp.HIGHS,verbose=False)
    return opt.status in (cp.OPTIMAL,cp.OPTIMAL_INACCURATE) and abs(cost-opt.value) <= 1e-6*max(1,abs(opt.value))
