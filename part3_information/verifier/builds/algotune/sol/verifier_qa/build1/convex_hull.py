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
        points=np.asarray(problem['points'],dtype=float)
        ids=np.asarray(solution['hull_vertices'])
        hp=np.asarray(solution['hull_points'],dtype=float)
        if ids.ndim!=1 or ids.size<3 or ids.dtype.kind not in 'iuf':return False
        if not np.isfinite(ids).all() or np.any(ids!=np.floor(ids)):return False
        ids=ids.astype(int)
        if np.any(ids<0) or np.any(ids>=len(points)) or len(set(ids.tolist()))!=len(ids):return False
        if hp.shape!=(len(ids),2) or not np.isfinite(hp).all():return False
        if not np.allclose(hp,points[ids],atol=1e-6,rtol=1e-5):return False
        e=np.roll(hp,-1,axis=0)-hp
        turns=e[:,0]*np.roll(e,-1,axis=0)[:,1]-e[:,1]*np.roll(e,-1,axis=0)[:,0]
        if np.any(turns<0):return False
        if np.sum(hp[:,0]*np.roll(hp[:,1],-1)-hp[:,1]*np.roll(hp[:,0],-1))<=0:return False
        for i in range(len(hp)):
            v=points-hp[i]
            cross=e[i,0]*v[:,1]-e[i,1]*v[:,0]
            if np.any(cross < -1e-9):return False
        return True
    except Exception:return False
