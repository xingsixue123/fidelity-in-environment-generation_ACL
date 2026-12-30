import numpy as np
import cvxpy as cp

def is_solution(problem, solution) -> bool:
    try:
        p=np.asarray(problem['points'],dtype=float); n,d=p.shape; e=solution['ellipsoid']
        x=np.asarray(e['X'],dtype=float); y=np.asarray(e['Y'],dtype=float); obj=float(solution['objective_value'])
        if x.shape!=(d,d) or y.shape!=(d,) or not (np.all(np.isfinite(x)) and np.all(np.isfinite(y)) and np.isfinite(obj)): return False
        if np.linalg.norm(x-x.T,ord='fro')>1e-6*max(1.,np.linalg.norm(x,ord='fro')): return False
        if np.linalg.eigvalsh(x)[0]<=0: return False
        sign,logdet=np.linalg.slogdet(x)
        if sign<=0 or abs(obj+logdet)>1e-4*max(1.,abs(obj)): return False
        if np.max(np.linalg.norm(p@x.T+y,axis=1))>1+2e-4: return False
        xx=cp.Variable((d,d),symmetric=True); yy=cp.Variable(d)
        opt=cp.Problem(cp.Minimize(-cp.log_det(xx)),[cp.norm(xx@v+yy,2)<=1 for v in p])
        opt.solve(solver=cp.CLARABEL)
        return bool(opt.status in ('optimal','optimal_inaccurate') and obj <= opt.value+2e-3*max(1.,abs(opt.value)))
    except Exception: return False
