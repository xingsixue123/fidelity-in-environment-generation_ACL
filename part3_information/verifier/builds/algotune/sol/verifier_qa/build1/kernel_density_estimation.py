import numpy as np
from sklearn.neighbors import KernelDensity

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
        X=np.asarray(problem['data_points'],dtype=float);Q=np.asarray(problem['query_points'],dtype=float)
        model=KernelDensity(kernel=problem['kernel'],bandwidth=float(problem['bandwidth'])).fit(X)
        ref=model.score_samples(Q)
        raw=solution['log_density']
        if not isinstance(raw,(list,tuple,np.ndarray)):return False
        out=np.asarray(raw,dtype=float)
        if out.shape!=ref.shape:return False
        finite=np.isfinite(ref)
        if not np.array_equal(np.isfinite(out),finite):return False
        return bool(np.allclose(out[finite],ref[finite],rtol=1e-4,atol=1e-6))
    except Exception:return False
