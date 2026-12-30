import numpy as np
import cvxpy as cp
from numbers import Real


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        d = points.shape[1]
        if any(np.asarray(solution['ellipsoid'][z]).dtype.kind not in 'biuf' for z in ('X', 'Y')):
            return False
        if not isinstance(solution['objective_value'], Real) or isinstance(solution['objective_value'], bool):
            return False
        X = np.asarray(solution['ellipsoid']['X'], dtype=float)
        Y = np.asarray(solution['ellipsoid']['Y'], dtype=float)
        claimed = float(solution['objective_value'])
        if X.shape != (d, d) or Y.shape != (d,) or not (np.isfinite(X).all() and np.isfinite(Y).all() and np.isfinite(claimed)):
            return False
        if not np.allclose(X, X.T, atol=1e-5) or np.linalg.eigvalsh(X).min() <= 0:
            return False
        val = -np.linalg.slogdet(X)[1]
        if abs(val-claimed) > 1e-4 * max(1, abs(val)):
            return False
        if np.max(np.linalg.norm(points @ X.T + Y, axis=1)) > 1 + 1e-4:
            return False
        xx = cp.Variable((d, d), symmetric=True)
        yy = cp.Variable(d)
        opt = cp.Problem(cp.Minimize(-cp.log_det(xx)), [cp.norm(xx @ p + yy, 2) <= 1 for p in points])
        opt.solve(solver=cp.CLARABEL)
        return bool(opt.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) and val <= opt.value + 2e-3 * max(1, abs(opt.value)))
    except Exception:
        return False
