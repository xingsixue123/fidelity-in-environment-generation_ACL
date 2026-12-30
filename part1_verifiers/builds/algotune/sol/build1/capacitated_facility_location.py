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
        if not _numeric_output(solution, allow_bool=True): return False
        f=np.asarray(problem['fixed_costs'],dtype=float);c=np.asarray(problem['transportation_costs'],dtype=float);d=np.asarray(problem['demands'],dtype=float);cap=np.asarray(problem['capacities'],dtype=float)
        n=len(f);m=len(d); y=np.asarray(solution['facility_status']); x=np.asarray(solution['assignments'],dtype=float); obj=float(solution['objective_value'])
        if y.shape!=(n,) or x.shape!=(n,m) or not (np.isfinite(x).all() and np.isfinite(obj)):return False
        if not np.all((y==0)|(y==1)) or not np.allclose(x,np.round(x),atol=1e-7,rtol=0) or not np.all((x>=-1e-7)&(x<=1+1e-7)):return False
        if not np.allclose(x.sum(axis=0),1,atol=1e-7,rtol=0):return False
        if np.any(x>y[:,None]+1e-7) or np.any(x@d>cap*y+1e-6):return False
        actual=f@y+np.sum(c*x)
        if abs(obj-actual)>1e-5*max(1,actual):return False
        yy=cp.Variable(n,boolean=True);xx=cp.Variable((n,m),boolean=True)
        constraints=[cp.sum(xx,axis=0)==1,xx@d<=cp.multiply(cap,yy),xx<=cp.reshape(yy,(n,1),order='F')]
        opt=cp.Problem(cp.Minimize(f@yy+cp.sum(cp.multiply(c,xx))),constraints)
        opt.solve(solver=cp.HIGHS,verbose=False)
        return opt.status in ('optimal','optimal_inaccurate') and actual<=opt.value+1e-5*max(1,opt.value)
    except BaseException:return False
