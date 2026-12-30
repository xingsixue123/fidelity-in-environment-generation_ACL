import numpy as np
from sklearn.linear_model import Lasso

def _plain(x, seen=None):
    if seen is None:
        seen = set()
    if x is None or isinstance(x, (bytes, int, float, bool, np.generic)):
        return True
    if type(x) is np.ndarray:
        if x.dtype.kind == 'O':
            ident = id(x)
            if ident in seen:
                return False
            seen.add(ident)
            try:
                return all(_plain(v, seen) for v in x.flat)
            finally:
                seen.remove(ident)
        return x.dtype.kind in 'biuf'
    if type(x) not in (dict, list, tuple):
        return False
    ident = id(x)
    if ident in seen:
        return False
    seen.add(ident)
    try:
        if type(x) is dict:
            return all(type(k) is str and _plain(v, seen) for k, v in x.items())
        return all(_plain(v, seen) for v in x)
    finally:
        seen.remove(ident)

def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution): return False
        X=np.asarray(problem['X'],dtype=float);y=np.asarray(problem['y'],dtype=float)
        w=np.asarray(solution,dtype=float)
        if w.shape!=(X.shape[1],) or not np.isfinite(w).all():return False
        def obj(v):return np.sum((y-X@v)**2)/(2*len(y))+0.1*np.sum(np.abs(v))
        try:
            ref=Lasso(alpha=0.1,fit_intercept=False).fit(X,y).coef_
        except Exception:ref=np.zeros(X.shape[1])
        return bool(obj(w)<=obj(ref)+1e-5)
    except Exception:return False
