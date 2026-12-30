
import numpy as np
import cvxpy as cp
def _check(problem,solution):
    p=np.asarray(problem['points'],dtype=float); d=p.shape[1]; z=solution['ellipsoid']
    x=np.asarray(z['X'],dtype=float); y=np.asarray(z['Y'],dtype=float); claimed=float(solution['objective_value'])
    if x.shape!=(d,d) or y.shape!=(d,) or not np.isfinite(x).all() or not np.isfinite(y).all() or not np.isfinite(claimed): return False
    if not np.allclose(x,x.T,atol=1e-6) or np.linalg.eigvalsh(x).min()<=0: return False
    actual=-np.linalg.slogdet(x)[1]
    if abs(actual-claimed)>1e-4*max(1.,abs(actual)) or np.max(np.linalg.norm(p@x.T+y,axis=1))>1+2e-4: return False
    X=cp.Variable((d,d),symmetric=True); Y=cp.Variable(d)
    prob=cp.Problem(cp.Minimize(-cp.log_det(X)),[cp.norm(X@row+Y)<=1 for row in p]); prob.solve(solver=cp.CLARABEL)
    return bool(prob.status in ('optimal','optimal_inaccurate') and actual<=prob.value+2e-3*max(1.,abs(prob.value)))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
