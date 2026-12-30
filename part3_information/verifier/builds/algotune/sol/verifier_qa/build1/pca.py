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
        X=np.asarray(problem['X'],dtype=float);k=int(problem['n_components']);n=X.shape[1]
        V=np.asarray(solution,dtype=float)
        if V.shape!=(k,n) or not np.isfinite(V).all():return False
        if not np.allclose(V@V.T,np.eye(k),rtol=1e-4,atol=1e-5):return False
        C=X-X.mean(axis=0)
        _,_,vt=np.linalg.svd(C,full_matrices=False)
        # Compare the principal subspaces; signs and rotations inside repeated-value blocks are free.
        proj=V.T@V; ref=vt[:k].T@vt[:k]
        return bool(np.allclose(proj,ref,rtol=1e-4,atol=1e-5))
    except Exception:return False
