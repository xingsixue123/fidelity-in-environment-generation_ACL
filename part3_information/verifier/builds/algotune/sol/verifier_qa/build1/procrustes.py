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
        A=np.asarray(problem['A'],dtype=float); B=np.asarray(problem['B'],dtype=float)
        G=np.asarray(solution['solution'],dtype=float); n=A.shape[0]
        if G.shape!=(n,n) or not np.isfinite(G).all():return False
        U,_,Vt=np.linalg.svd(B@A.T)
        ref=U@Vt
        return bool(np.allclose(G,ref,atol=1e-5,rtol=1e-5) and np.allclose(G.T@G,np.eye(n),atol=1e-5,rtol=0))
    except Exception:return False
