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
        if y.shape!=y0.shape or not np.isfinite(y).all() or np.any(y < -1e-10):return False
        if abs(float(y.sum()-y0.sum()))>5e-6:return False
        k1,k2,k3=problem['k']
        def rhs(t,z):
            a,b,c=z
            return (-k1*a+k3*b*c,k1*a-k2*b*b-k3*b*c,k2*b*b)
        span=(problem['t0'],problem['t1'])
        r=solve_ivp(rhs,span,y0,method='Radau',rtol=1e-11,atol=1e-9)
        b=solve_ivp(rhs,span,y0,method='BDF',rtol=5e-10,atol=1e-9)
        if not r.success or not b.success:return False
        rr=r.y[:,-1];bb=b.y[:,-1]
        close=np.all(np.abs(rr-bb)<=5e-9+5e-6*np.abs(rr))
        rt,at=(3e-6,3e-9) if close else (1e-5,1e-8)
        return bool(np.all(np.abs(y-rr)<=at+rt*np.abs(rr)) and np.all(np.abs(y-bb)<=at+rt*np.abs(bb)))
    except Exception:return False
