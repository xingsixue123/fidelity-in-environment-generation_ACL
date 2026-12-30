import numpy as np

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
        if not isinstance(solution,dict):return False
        A=np.asarray(problem['A'],dtype=float); X=np.asarray(solution['X'],dtype=float)
        if X.shape!=A.shape or not np.isfinite(X).all():return False
        if not np.allclose(X,X.T,atol=1e-8,rtol=1e-5):return False
        if np.linalg.eigvalsh((X+X.T)/2).min() < -1e-5:return False
        w=np.linalg.eigvalsh(A)
        ref=float(np.sum(np.minimum(w,0)**2))
        obj=float(np.sum((A-X)**2))
        return bool(obj <= ref*(1+1e-5)+1e-8)
    except Exception:return False
