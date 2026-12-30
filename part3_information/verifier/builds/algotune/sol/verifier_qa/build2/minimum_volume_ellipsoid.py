import numpy as np
import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        n,d = points.shape
        obj = float(solution['objective_value'])
        ell = solution['ellipsoid']
        X = np.asarray(ell['X'], dtype=float)
        Y = np.asarray(ell['Y'], dtype=float)
        if X.shape != (d,d) or Y.shape != (d,) or not np.isfinite(X).all() or not np.isfinite(Y).all() or not np.isfinite(obj):
            return False
        if not np.allclose(X,X.T,rtol=1e-5,atol=1e-8) or np.linalg.eigvalsh((X+X.T)/2).min() < -1e-8:
            return False
        if np.max(np.linalg.norm(points @ X.T + Y,axis=1)) > 1+1e-8:
            return False
        sign, logdet = np.linalg.slogdet(X)
        if sign <= 0 or not np.isclose(obj,-logdet,rtol=1e-5,atol=1e-8):
            return False
        Z = cp.Variable((d,d), symmetric=True)
        b = cp.Variable(d)
        p = cp.Problem(cp.Minimize(-cp.log_det(Z)), [cp.norm(Z@a+b,2)<=1 for a in points])
        p.solve(solver=cp.CLARABEL, verbose=False)
        if p.status not in (cp.OPTIMAL,cp.OPTIMAL_INACCURATE) or p.value is None or not np.isfinite(p.value):
            return False
        return abs(obj-p.value) <= .01*abs(p.value)+1e-8
    except Exception:
        return False
