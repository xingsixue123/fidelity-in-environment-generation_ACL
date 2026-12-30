import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float)
        w = np.asarray(solution, dtype=float)
        if w.shape != (X.shape[1],) or not np.isfinite(w).all():
            return False
        try:
            ref = Lasso(alpha=.1, fit_intercept=False).fit(X, y).coef_
        except Exception:
            ref = np.zeros(X.shape[1])
        def obj(v):
            return np.sum((y-X@v)**2)/(2*len(y)) + .1*np.sum(abs(v))
        return obj(w) <= obj(ref)+1e-5
    except Exception:
        return False
