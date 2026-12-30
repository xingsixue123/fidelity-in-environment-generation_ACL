import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        ellipsoid = solution["ellipsoid"]
        X = np.asarray(ellipsoid["X"], dtype=float)
        Y = np.asarray(ellipsoid["Y"], dtype=float).ravel()
        claimed = float(solution["objective_value"])
        m, d = points.shape
        if points.ndim != 2 or X.shape != (d, d) or Y.shape != (d,):
            return False
        if not np.all(np.isfinite(points)) or not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)):
            return False
        if np.max(np.abs(X - X.T)) > 1e-7 * max(1, np.max(np.abs(X))):
            return False
        X = (X + X.T) / 2
        eigenvalues = np.linalg.eigvalsh(X)
        if np.min(eigenvalues) <= 1e-10 * max(1, np.max(np.abs(eigenvalues))):
            return False
        slack = np.linalg.norm(points @ X.T + Y, axis=1) - 1
        if np.max(slack) > 1e-6 * max(1, np.max(np.abs(slack))):
            return False
        objective = -np.linalg.slogdet(X)[1]
        if not np.isfinite(objective) or abs(objective - claimed) > 1e-5 * max(1, abs(objective)):
            return False
        reference = cp.Variable((d, d), symmetric=True)
        center = cp.Variable(d)
        constraints = [cp.SOC(1, reference @ points[i] + center) for i in range(m)]
        reference_problem = cp.Problem(cp.Minimize(-cp.log_det(reference)), constraints)
        try:
            reference_problem.solve(solver=cp.CLARABEL, verbose=False)
        except Exception:
            return False
        if reference_problem.status not in ("optimal", "optimal_inaccurate"):
            return False
        return bool(claimed <= reference_problem.value + 1e-5 * max(1, abs(reference_problem.value)))
    except Exception:
        return False
