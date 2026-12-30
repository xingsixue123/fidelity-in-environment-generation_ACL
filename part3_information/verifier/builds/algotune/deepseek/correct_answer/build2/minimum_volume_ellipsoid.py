import logging
import warnings

import numpy as np

logging.getLogger("cvxpy").setLevel(logging.CRITICAL)
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    import cvxpy as cp


def _optimal_objective(points):
    n, d = points.shape
    if d == 0:
        return 0.0
    x_var = cp.Variable((d, d), symmetric=True)
    y_var = cp.Variable(d)
    constraints = []
    for i in range(n):
        constraints.append(cp.SOC(1.0, x_var @ points[i] + y_var))
    problem = cp.Problem(cp.Minimize(-cp.log_det(x_var)), constraints)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        problem.solve(solver=cp.CLARABEL, verbose=False)
    if problem.status not in ("optimal", "optimal_inaccurate"):
        return None
    return float(problem.value)


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2:
            return False
        n, d = points.shape

        objective_value = float(solution["objective_value"])
        ellipsoid = solution["ellipsoid"]
        x = np.asarray(ellipsoid["X"], dtype=float)
        y = np.asarray(ellipsoid["Y"], dtype=float).reshape(-1)
        if x.shape != (d, d) or y.size != d or not np.isfinite(objective_value):
            return False
        if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
            return False

        scale = max(1.0, float(np.max(np.abs(points))) if points.size else 1.0)
        if np.linalg.norm(x - x.T) > 1e-6 * scale:
            return False
        symmetric = 0.5 * (x + x.T)
        eigenvalues = np.linalg.eigvalsh(symmetric)
        if eigenvalues.size and float(np.min(eigenvalues)) <= 0.0:
            return False

        inside = np.linalg.norm(points @ symmetric + y.reshape(1, -1), axis=1)
        if np.any(inside > 1.0 + 1e-5 * scale):
            return False

        sign, logdet = np.linalg.slogdet(symmetric)
        if sign <= 0 or not np.isfinite(logdet):
            return False
        computed = float(-logdet)
        if abs(computed - objective_value) > 1e-5 * max(1.0, abs(computed), abs(objective_value)):
            return False

        optimum = _optimal_objective(points)
        if optimum is None:
            return False
        if abs(computed - optimum) > 1e-4 * max(1.0, abs(optimum)):
            return False
        return True
    except Exception:
        return False
