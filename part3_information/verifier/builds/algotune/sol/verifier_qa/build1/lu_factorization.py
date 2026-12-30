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
        if not isinstance(solution, dict) or not isinstance(solution.get('LU'), dict):
            return False
        A = np.asarray(problem['matrix'], dtype=float)
        n = A.shape[0]
        d = solution['LU']
        P,L,U = (np.asarray(d[x], dtype=float) for x in ('P','L','U'))
        if any(a.shape != (n,n) or not np.isfinite(a).all() for a in (P,L,U)):
            return False
        if np.max(np.abs(P - np.round(P))) > 1e-8 or not np.all((np.round(P)==0)|(np.round(P)==1)):
            return False
        if not (np.all(np.sum(np.round(P),axis=0)==1) and np.all(np.sum(np.round(P),axis=1)==1)):
            return False
        if np.max(np.abs(np.triu(L,1)),initial=0)>1e-8 or np.max(np.abs(np.tril(U,-1)),initial=0)>1e-8:
            return False
        return bool(np.allclose(P@L@U,A,rtol=1e-6,atol=1e-6))
    except Exception:
        return False
