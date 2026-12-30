import numpy as np
import cvxpy as cp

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
        if not isinstance(solution,dict) or 'objective_value' not in solution:return False
        f=np.asarray(problem['fixed_costs'],dtype=float); cap=np.asarray(problem['capacities'],dtype=float)
        dem=np.asarray(problem['demands'],dtype=float); c=np.asarray(problem['transportation_costs'],dtype=float)
        raw=solution['facility_status']
        if not isinstance(raw,(list,tuple,np.ndarray)) or len(raw)!=len(f):return False
        if any(not isinstance(v,(bool,int,float,np.bool_,np.integer,np.floating)) or not np.isfinite(v) for v in raw):return False
        y=np.asarray([bool(v) for v in raw],dtype=float)
        x=np.asarray(solution['assignments'],dtype=float)
        if x.shape!=(len(f),len(dem)) or not np.isfinite(x).all():return False
        x=np.clip(np.round(x),0,1)
        if not np.all(x.sum(axis=0)==1) or np.any(x>y[:,None]):return False
        if np.any(x@dem>cap*y+1e-6):return False
        obj=float(f@y+np.sum(c*x))
        yy=cp.Variable(len(f),boolean=True);xx=cp.Variable((len(f),len(dem)),boolean=True)
        cons=[cp.sum(xx,axis=0)==1,xx<=yy[:,None],cp.sum(cp.multiply(xx,dem[None,:]),axis=1)<=cp.multiply(cap,yy)]
        p=cp.Problem(cp.Minimize(f@yy+cp.sum(cp.multiply(c,xx))),cons)
        p.solve(solver=cp.HIGHS,verbose=False)
        if p.status not in (cp.OPTIMAL,cp.OPTIMAL_INACCURATE) or p.value is None or not np.isfinite(p.value):return False
        return obj<=1.01*p.value+1e-6
    except Exception:return False
