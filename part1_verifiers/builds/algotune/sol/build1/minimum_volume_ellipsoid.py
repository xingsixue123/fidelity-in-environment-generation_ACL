import numpy as np
import cvxpy as cp

def _numeric_output(value, allow_none=False, allow_bool=False):
    if value is None: return allow_none
    if isinstance(value, (bool, np.bool_)): return allow_bool
    if isinstance(value, (int, float, complex, np.number)): return True
    if isinstance(value, np.ndarray):
        if value.dtype == object: return _numeric_output(value.tolist(), allow_none, allow_bool)
        return np.issubdtype(value.dtype, np.number)
    if isinstance(value, dict): return all(_numeric_output(x, allow_none, allow_bool) for x in value.values())
    if isinstance(value, (list, tuple)): return all(_numeric_output(x, allow_none, allow_bool) for x in value)
    return False

def is_solution(problem, solution) -> bool:
    try:
        if not _numeric_output(solution): return False
        points=np.asarray(problem['points'],dtype=float);n,d=points.shape
        z=solution['ellipsoid'];X=np.asarray(z['X'],dtype=float);Y=np.asarray(z['Y'],dtype=float);obj=float(solution['objective_value'])
        if X.shape!=(d,d) or Y.shape!=(d,) or not (np.isfinite(X).all() and np.isfinite(Y).all() and np.isfinite(obj)):return False
        if not np.allclose(X,X.T,atol=2e-5,rtol=0) or np.linalg.eigvalsh(X).min()<=0:return False
        if np.max(np.linalg.norm(points@X.T+Y,axis=1))>1+2e-4:return False
        sign,logdet=np.linalg.slogdet(X)
        if sign!=1 or abs(obj+logdet)>2e-3:return False
        V=cp.Variable((d,d),symmetric=True);b=cp.Variable(d)
        model=cp.Problem(cp.Minimize(-cp.log_det(V)),[cp.norm(V@p+b)<=1 for p in points])
        model.solve(solver=cp.CLARABEL,verbose=False)
        return model.status in ('optimal','optimal_inaccurate') and -logdet<=model.value+3e-3
    except BaseException:return False
