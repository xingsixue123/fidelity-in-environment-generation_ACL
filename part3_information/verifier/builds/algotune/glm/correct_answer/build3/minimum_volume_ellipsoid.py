import numpy as np
import cvxpy as cp


def _finite(value):
    try:
        array = np.asarray(value, dtype=float)
    except Exception:
        return False
    return array.size == 1 and bool(np.isfinite(array).all())


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        objective = solution["objective_value"]
        ellipsoid = solution["ellipsoid"]
        x = np.asarray(ellipsoid["X"], dtype=float)
        y = np.asarray(ellipsoid["Y"], dtype=float)
    except Exception:
        return False

    try:
        if points.ndim != 2 or x.ndim != 2 or y.ndim != 1:
            return False
        d = points.shape[1]
        if x.shape != (d, d) or y.shape != (d,) or not _finite(objective):
            return False
        if not (np.isfinite(points).all() and np.isfinite(x).all() and np.isfinite(y).all()):
            return False
        if np.max(np.abs(x - x.T)) > 1e-6 * (1.0 + np.linalg.norm(x)):
            return False
        x = 0.5 * (x + x.T)
        eigenvalues = np.linalg.eigvalsh(x)
        if np.min(eigenvalues) <= -1e-7 * max(1.0, np.linalg.norm(x, ord=2)):
            return False
        constraints = np.linalg.norm(points @ x + y[None, :], axis=1)
        if np.max(constraints) > 1.0 + 1e-6 * (1.0 + np.max(np.abs(points))):
            return False
        variable_x = cp.Variable((d, d), symmetric=True)
        variable_y = cp.Variable(d)
        solver_problem = cp.Problem(
            cp.Minimize(-cp.log_det(variable_x)),
            [cp.norm(points @ variable_x + variable_y[None, :], axis=1) <= 1],
        )
        solver_problem.solve(solver=cp.CLARABEL, verbose=False)
        if solver_problem.status not in ("optimal", "optimal_inaccurate") or not np.isfinite(solver_problem.value):
            return False
        sign, log_determinant = np.linalg.slogdet(x)
        if sign <= 0:
            return False
        candidate_objective = float(-log_determinant)
        tolerance = 1e-4 * (1.0 + abs(solver_problem.value))
        return (
            candidate_objective <= solver_problem.value + tolerance
            and abs(candidate_objective - float(objective)) <= tolerance
        )
    except Exception:
        return False
