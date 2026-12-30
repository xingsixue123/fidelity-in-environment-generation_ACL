import numpy as np
from scipy.integrate import solve_ivp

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
        y=np.asarray(solution,dtype=float);y0=np.asarray(problem['y0'],dtype=float)
        if y.shape!=y0.shape or not np.isfinite(y).all() or np.any(y<0):return False
        p=problem['params']; a,b,d,g=(p[x] for x in ('alpha','beta','delta','gamma'))
        def rhs(t,z):
            x,v=z
            return (a*x-b*x*v,d*x*v-g*v)
        sol=solve_ivp(rhs,(problem['t0'],problem['t1']),y0,method='RK45',rtol=1e-10,atol=1e-10)
        if not sol.success:return False
        ref=sol.y[:,-1]
        return bool(np.all(np.abs(y-ref)<=1e-8+1e-5*np.abs(ref)))
    except Exception:return False
