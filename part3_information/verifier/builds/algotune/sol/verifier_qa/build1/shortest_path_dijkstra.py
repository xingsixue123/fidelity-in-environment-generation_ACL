import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path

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
        raw=solution['distance_matrix']
        try:
            G=csr_matrix((problem['data'],problem['indices'],problem['indptr']),shape=problem['shape'])
            ref=shortest_path(G,method='D',directed=False)
        except Exception:
            return isinstance(raw,(list,tuple,np.ndarray)) and np.shape(raw)==(0,)
        if not isinstance(raw,(list,tuple,np.ndarray)) or np.shape(raw)!=ref.shape:return False
        out=np.empty(ref.shape,dtype=float)
        for i,row in enumerate(raw):
            for j,x in enumerate(row):out[i,j]=float('inf') if x is None else float(x)
        if np.any(np.isnan(out)) or np.any(np.isneginf(out)):return False
        if not np.array_equal(np.isinf(out),np.isinf(ref)):return False
        return bool(np.allclose(out[np.isfinite(ref)],ref[np.isfinite(ref)],rtol=1e-5,atol=1e-8))
    except Exception:return False
