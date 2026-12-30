import numpy as np

def _plain(x, seen=None):
    if seen is None:
        seen = set()
    if x is None or isinstance(x, (str, bytes, int, float, complex, bool, np.generic)):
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
        return x.dtype.kind in 'biufcUS'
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
        if not isinstance(solution,(list,tuple,np.ndarray)):return False
        z=np.asarray(solution,dtype=complex)
        if z.ndim!=1 or not np.isfinite(z).all():return False
        ref=np.roots(problem)
        ref=np.asarray(sorted(ref,key=lambda v:(v.real,v.imag),reverse=True))
        return bool(z.shape==ref.shape and np.linalg.norm(z-ref)/(np.linalg.norm(ref)+1e-12)<=1e-6)
    except Exception:return False
