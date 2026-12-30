import numpy as np
from sklearn.cluster import KMeans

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
        X=np.asarray(problem['X'],dtype=float);k=int(problem['k'])
        if not isinstance(solution,(list,tuple,np.ndarray)):return False
        labels=np.asarray(solution)
        if labels.shape!=(len(X),) or labels.dtype.kind not in 'iu':return False
        if np.any(labels<0) or np.any(labels>=k):return False
        def cost(lab):
            total=0.0
            for i in np.unique(lab):
                block=X[lab==i]
                total+=float(np.sum((block-block.mean(axis=0))**2))
            return total
        try:ref=KMeans(n_clusters=k).fit(X).labels_
        except Exception:ref=np.zeros(len(X),dtype=int)
        return 0.95*cost(labels)<=cost(ref)+1e-5
    except Exception:return False
