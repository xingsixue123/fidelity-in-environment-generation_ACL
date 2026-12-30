import numpy as np
import cvxpy as cp
import functools
from numbers import Number

def safe(f):
    @functools.wraps(f)
    def wrapped(problem, solution):
        try:
            return bool(f(problem, solution))
        except Exception:
            return False
    return wrapped

def array(x, shape=None, complex_ok=False):
    raw = np.asarray(x)
    if raw.dtype.kind == 'O' and all(isinstance(v, Number) for v in raw.flat):
        pass
    elif raw.dtype.kind not in 'biufc' and not (complex_ok and raw.dtype.kind in 'US'):
        raise ValueError("not numeric")
    a = np.asarray(x, dtype=complex if complex_ok else float)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    if not np.all(np.isfinite(a)):
        raise ValueError("nonfinite")
    return a

def number(x):
    a = array(x, ())
    return float(a)

def close(a, b, rtol=1e-6, atol=1e-8):
    return np.allclose(a, b, rtol=rtol, atol=atol)

@safe
def is_solution(problem, solution):
    points = array(problem['points'])
    n,d = points.shape
    X = array(solution['ellipsoid']['X'], (d,d))
    Y = array(solution['ellipsoid']['Y'], (d,))
    value = number(solution['objective_value'])
    if not close(X,X.T,rtol=1e-6,atol=1e-6) or np.linalg.eigvalsh(X).min() <= 0:
        return False
    if np.max(np.linalg.norm(points @ X.T + Y,axis=1)) > 1+1e-5:
        return False
    sign,ld = np.linalg.slogdet(X)
    if sign<=0 or abs(value+ld)>1e-5*max(1.,abs(ld)):
        return False
    Z=cp.Variable((d,d),symmetric=True)
    b=cp.Variable(d)
    ref=cp.Problem(cp.Minimize(-cp.log_det(Z)),[cp.SOC(1,Z@point+b) for point in points])
    ref.solve(solver=cp.CLARABEL,verbose=False)
    return ref.status in ('optimal','optimal_inaccurate') and value <= ref.value+1e-4*max(1.,abs(ref.value))
