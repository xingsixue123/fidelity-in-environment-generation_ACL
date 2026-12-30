import numpy as np
from sklearn.linear_model import Lasso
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

@safe
def is_solution(problem, solution):
    X = array(problem['X'])
    y = array(problem['y'], (len(X),))
    n, d = X.shape
    w = array(solution, (d,))
    alpha = 0.1
    def objective(v):
        r=y-X@v
        return 0.5*np.dot(r,r)/n + alpha*np.abs(v).sum()
    target=Lasso(alpha=alpha,fit_intercept=False,tol=1e-8,max_iter=10000).fit(X,y)
    optimum=objective(target.coef_)
    return objective(w) <= optimum + 2e-6*max(1.,optimum)
