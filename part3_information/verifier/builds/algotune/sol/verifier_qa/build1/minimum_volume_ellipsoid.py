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
        if not isinstance(solution,dict) or not isinstance(solution.get('ellipsoid'),dict):return False
        points=np.asarray(problem['points'],dtype=float);d=points.shape[1]
        X=np.asarray(solution['ellipsoid']['X'],dtype=float);Y=np.asarray(solution['ellipsoid']['Y'],dtype=float)
        obj=float(solution['objective_value'])
        if X.shape!=(d,d) or Y.shape!=(d,) or not (np.isfinite(X).all() and np.isfinite(Y).all() and np.isfinite(obj)):return False
        if not np.allclose(X,X.T,rtol=1e-5,atol=1e-8):return False
        if np.linalg.eigvalsh((X+X.T)/2).min() < -1e-8:return False
        sign,ld=np.linalg.slogdet(X)
        if sign<=0 or not np.isfinite(ld):return False
        if not np.isclose(obj,-ld,rtol=1e-5,atol=1e-8):return False
        if np.any(np.linalg.norm(points@X.T+Y,axis=1)>1+1e-8):return False
        XX=cp.Variable((d,d),symmetric=True); YY=cp.Variable(d)
        p=cp.Problem(cp.Minimize(-cp.log_det(XX)),[cp.norm(XX@a+YY)<=1 for a in points])
        p.solve(solver=cp.CLARABEL,verbose=False)
        if p.status not in (cp.OPTIMAL,cp.OPTIMAL_INACCURATE) or p.value is None or not np.isfinite(p.value):return False
        return abs(obj-p.value)<=0.01*abs(p.value)+1e-8
    except Exception:return False
