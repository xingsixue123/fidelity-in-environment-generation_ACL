import numpy as np
import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        d = points.shape[1]
        ellipsoid = solution['ellipsoid']
        x = np.asarray(ellipsoid['X'], dtype=float)
        y = np.asarray(ellipsoid['Y'], dtype=float)
        reported = float(solution['objective_value'])
        if x.shape != (d, d) or y.shape != (d,) or not (np.isfinite(x).all() and np.isfinite(y).all() and np.isfinite(reported)):
            return False
        if np.linalg.norm(x - x.T) > 1e-6 * max(1, np.linalg.norm(x)):
            return False
        sign, logdet = np.linalg.slogdet(x)
        if sign <= 0 or np.linalg.eigvalsh(x).min() <= 0:
            return False
        objective = -logdet
        if abs(reported - objective) > 1e-4 * max(1, abs(objective)):
            return False
        if np.max(np.linalg.norm(points @ x.T + y, axis=1)) > 1 + 2e-4:
            return False
        optx = cp.Variable((d, d), symmetric=True)
        opty = cp.Variable(d)
        constraints = [cp.norm(optx @ p + opty) <= 1 for p in points]
        model = cp.Problem(cp.Minimize(-cp.log_det(optx)), constraints)
        optimum = model.solve(solver=cp.CLARABEL)
        return bool(model.status in ('optimal', 'optimal_inaccurate')
                    and objective <= optimum + 2e-3 * max(1, abs(optimum)))
    except BaseException:
        return False
