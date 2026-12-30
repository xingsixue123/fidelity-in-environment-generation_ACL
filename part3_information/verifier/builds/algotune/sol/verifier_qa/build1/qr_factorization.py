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
        if not isinstance(solution, dict) or not isinstance(solution.get('QR'), dict):
            return False
        A=np.asarray(problem['matrix'],dtype=float)
        n,m=A.shape
        d=solution['QR']
        Q=np.asarray(d['Q'],dtype=float); R=np.asarray(d['R'],dtype=float)
        if Q.shape!=(n,n) or R.shape!=(n,m) or not (np.isfinite(Q).all() and np.isfinite(R).all()):
            return False
        if np.max(np.abs(np.tril(R[:,:n],-1)),initial=0)>1e-6:
            return False
        return bool(np.allclose(Q.T@Q,np.eye(n),atol=1e-6,rtol=0) and np.allclose(Q@R,A,atol=1e-6,rtol=0))
    except Exception:
        return False
