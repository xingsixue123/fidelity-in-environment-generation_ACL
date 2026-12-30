import numpy as np
import cvxpy as cp


def is_solution(problem, solution):
    try:
        points = np.asarray(problem["points"], dtype=float)
        ellipsoid = solution["ellipsoid"]
        matrix = np.asarray(ellipsoid["X"], dtype=float)
        center = np.asarray(ellipsoid["Y"], dtype=float)
        if points.ndim != 2 or not points.size:
            return False
        if matrix.shape != (points.shape[1], points.shape[1]) or center.shape != (points.shape[1],):
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(center)):
            return False
        if not np.allclose(matrix, matrix.T, atol=1e-7):
            return False
        if np.linalg.eigvalsh(matrix).min() <= 1e-8:
            return False
        if np.max(np.linalg.norm(points @ matrix + center, axis=1)) > 1 + 1e-6:
            return False
        objective = float(solution["objective_value"])
        computed = -np.linalg.slogdet(matrix)[1]
        if not np.isfinite(objective) or abs(objective - computed) > 1e-5 * max(1, abs(computed)):
            return False
        variable_x = cp.Variable((points.shape[1], points.shape[1]), symmetric=True)
        variable_y = cp.Variable(points.shape[1])
        constraints = [cp.norm(points @ variable_x + variable_y[None, :], axis=1) <= 1]
        reference = cp.Problem(cp.Minimize(-cp.log_det(variable_x)), constraints)
        reference.solve(solver=cp.CLARABEL, verbose=False)
        if reference.status not in ("optimal", "optimal_inaccurate"):
            return False
        return objective <= reference.value + 1e-4 * max(1, abs(reference.value))
    except Exception:
        return False

