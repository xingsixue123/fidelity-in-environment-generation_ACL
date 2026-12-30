import numpy as np
import cvxpy as cp

def is_solution(problem, solution) -> bool:
    try:
        pts=np.asarray(problem['points'],dtype=float)
        n,d=pts.shape
        X=np.asarray(solution['ellipsoid']['X'],dtype=float)
        Y=np.asarray(solution['ellipsoid']['Y'],dtype=float)
        value=float(solution['objective_value'])
        if X.shape!=(d,d) or Y.shape!=(d,) or not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)) or not np.isfinite(value):
            return False
        if np.linalg.norm(X-X.T,ord='fro')>1e-7*max(1.,np.linalg.norm(X,ord='fro')):
            return False
        sign,logdet=np.linalg.slogdet(X)
        if sign!=1 or np.linalg.eigvalsh((X+X.T)/2).min()<=0 or abs(value+logdet)>1e-4*max(1.,abs(logdet)):
            return False
        if np.linalg.norm(pts@X.T+Y,axis=1).max()>1+2e-5:
            return False
        Z=cp.Variable((d,d),symmetric=True); b=cp.Variable(d)
        objective=cp.Problem(cp.Minimize(-cp.log_det(Z)),[cp.norm(Z@p+b,2)<=1 for p in pts])
        objective.solve(solver=cp.CLARABEL)
        return bool(objective.status in ('optimal','optimal_inaccurate') and -logdet<=objective.value+3e-4*max(1.,abs(objective.value)))
    except Exception:
        return False
