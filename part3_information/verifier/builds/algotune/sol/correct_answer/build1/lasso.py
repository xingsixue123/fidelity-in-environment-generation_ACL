import numpy as np
from sklearn.linear_model import Lasso

def is_solution(problem, solution) -> bool:
    try:
        X=np.asarray(problem['X'],dtype=float)
        y=np.asarray(problem['y'],dtype=float)
        w=np.asarray(solution,dtype=float)
        if w.shape!=(X.shape[1],) or not np.all(np.isfinite(w)):
            return False
        n=len(y); alpha=0.1
        r=y-X@w
        achieved=r@r/(2*n)+alpha*np.abs(w).sum()
        reference=Lasso(alpha=alpha,fit_intercept=False,tol=1e-8,max_iter=100000).fit(X,y)
        r0=y-X@reference.coef_
        optimum=r0@r0/(2*n)+alpha*np.abs(reference.coef_).sum()
        return achieved <= optimum+1e-5*max(1,optimum)
    except Exception:
        return False
