import numpy as np
from scipy.linalg import sqrtm

def _plain(x, seen=None):
    if seen is None:
        seen = set()
    if x is None or isinstance(x, (str, bytes, int, float, complex, bool, np.generic)):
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
        return x.dtype.kind in 'biufcUS'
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
        if not isinstance(solution,dict) or not isinstance(solution.get('sqrtm'),dict):
            return False
        rows=solution['sqrtm'].get('X')
        if not isinstance(rows,list):
            return False
        A=np.asarray(problem['matrix'],dtype=complex)
        if rows==[]:
            try:
                sqrtm(A)
                return False
            except Exception:
                return True
        if not all(isinstance(row,list) for row in rows):
            return False
        X=np.asarray(rows,dtype=complex)
        if X.shape!=A.shape or not np.isfinite(X).all():
            return False
        return bool(np.allclose(X@X,A,rtol=1e-5,atol=1e-8))
    except Exception:
        return False
