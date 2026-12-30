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
        points=np.asarray(problem['points'],dtype=float); queries=np.asarray(problem['queries'],dtype=float)
        nq=len(queries); k=min(int(problem['k']),len(points))
        raw=solution['indices']
        if not isinstance(raw,(list,tuple,np.ndarray)):return False
        ids=np.asarray(raw)
        d=np.asarray(solution['distances'],dtype=float)
        if ids.shape!=(nq,k) or d.shape!=(nq,k) or ids.dtype.kind not in 'iu':return False
        if not np.isfinite(d).all() or np.any(d < -1e-5) or np.any(np.diff(d,axis=1)<-1e-5):return False
        if np.any(ids<0) or np.any(ids>=len(points)):return False
        for q in range(nq):
            if len(set(ids[q].tolist()))!=k:return False
            all_d=np.sum((points-queries[q])**2,axis=1)
            actual=all_d[ids[q]]
            best=np.partition(all_d,k-1)[:k]
            best.sort()
            if not np.allclose(d[q],actual,rtol=1e-4,atol=1e-4):return False
            if not np.allclose(d[q],best,rtol=1e-4,atol=1e-4):return False
        return True
    except Exception:return False
