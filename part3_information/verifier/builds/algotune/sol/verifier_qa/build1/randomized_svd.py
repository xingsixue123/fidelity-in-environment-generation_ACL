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
        A=np.asarray(problem['matrix'],dtype=float); n,m=A.shape; k=int(problem['n_components'])
        U=np.asarray(solution['U'],dtype=float); S=np.asarray(solution['S'],dtype=float); V=np.asarray(solution['V'],dtype=float)
        if U.shape!=(n,k) or S.shape!=(k,) or V.shape!=(m,k):return False
        if not all(np.isfinite(x).all() for x in (U,S,V)):return False
        if np.any(S<0) or np.any(np.diff(S)>0):return False
        if not np.allclose(U.T@U,np.eye(k),atol=1e-5,rtol=0) or not np.allclose(V.T@V,np.eye(k),atol=1e-5,rtol=0):return False
        base={'ill_conditioned':1.0,'sparse':0.75,'low_rank':0.4}.get(problem.get('matrix_type'),0.5)
        tol=min(0.9,base*(1+max(n,m)/2000)*(1+2*(1-k/min(n,m))))
        err=np.linalg.norm(A-(U*S)@V.T,'fro')/max(1,np.linalg.norm(A,'fro'))
        return bool(err<=tol)
    except Exception:return False
