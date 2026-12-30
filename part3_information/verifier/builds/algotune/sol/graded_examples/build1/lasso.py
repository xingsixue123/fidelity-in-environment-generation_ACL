
import numpy as np
from sklearn.linear_model import Lasso
def _check(problem,solution):
    x=np.asarray(problem['X'],dtype=float); y=np.asarray(problem['y'],dtype=float); w=np.asarray(solution,dtype=float)
    n,d=x.shape
    if w.shape!=(d,) or not np.isfinite(w).all(): return False
    ref=Lasso(alpha=0.1,fit_intercept=False,max_iter=10000,tol=1e-8).fit(x,y).coef_
    f=lambda z: np.sum((x@z-y)**2)/(2*n)+0.1*np.sum(np.abs(z))
    return bool(f(w)<=f(ref)+1e-5*max(1.,f(ref)))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
