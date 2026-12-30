import numpy as np
import cvxpy as cp

def is_solution(problem, solution) -> bool:
    try:
        points=np.asarray(problem['points'],dtype=float)
        n,d=points.shape
        obj=solution['ellipsoid']
        X=np.asarray(obj['X'],dtype=float); Y=np.asarray(obj['Y'],dtype=float)
        value=float(solution['objective_value'])
        if X.shape!=(d,d) or Y.shape!=(d,) or not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)) or not np.isfinite(value):
            return False
        if np.linalg.norm(X-X.T)>1e-6*max(1,np.linalg.norm(X)) or np.min(np.linalg.eigvalsh((X+X.T)/2))<=0:
            return False
        actual=-np.linalg.slogdet(X)[1]
        if abs(value-actual)>1e-3*max(1,abs(actual)) or np.max(np.linalg.norm(points@X.T+Y,axis=1))>1+1e-4:
            return False
        Z=cp.Variable((d,d),symmetric=True); b=cp.Variable(d)
        ref=cp.Problem(cp.Minimize(-cp.log_det(Z)),[cp.norm(Z@p+b,2)<=1 for p in points])
        ref.solve(solver=cp.CLARABEL)
        return ref.status in ('optimal','optimal_inaccurate') and actual <= ref.value+2e-3*max(1,abs(ref.value))
    except Exception:
        return False
