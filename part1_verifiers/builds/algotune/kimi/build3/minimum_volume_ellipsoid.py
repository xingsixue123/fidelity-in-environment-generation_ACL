import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        n, dimension = points.shape
        ellipsoid = solution["ellipsoid"]
        transform = np.asarray(ellipsoid["X"], dtype=float)
        offset = np.asarray(ellipsoid["Y"], dtype=float)
        reported_objective = float(solution["objective_value"])
        if transform.shape != (dimension, dimension) or offset.shape != (dimension,):
            return False
        if not all(np.all(np.isfinite(array)) for array in (transform, offset)) or not np.isfinite(reported_objective):
            return False
        scale = max(1.0, float(np.linalg.norm(transform, ord=2)))
        if not np.allclose(transform, transform.T, rtol=1e-7, atol=1e-8 * scale):
            return False
        symmetric = (transform + transform.T) / 2
        if float(np.min(np.linalg.eigvalsh(symmetric))) <= -1e-8 * scale:
            return False
        sign, log_determinant = np.linalg.slogdet(symmetric)
        if sign <= 0 or not np.isfinite(log_determinant):
            return False
        candidate_objective = float(-log_determinant)
        if abs(reported_objective - candidate_objective) > 2e-5 * max(1.0, abs(candidate_objective)):
            return False
        norms = np.linalg.norm(points @ transform.T + offset, axis=1)
        if np.any(norms > 1.0 + 2e-5):
            return False
        variable_x = cp.Variable((dimension, dimension), symmetric=True)
        variable_y = cp.Variable(dimension)
        constraints = [cp.SOC(1, variable_x @ points[i] + variable_y) for i in range(n)]
        reference = cp.Problem(cp.Minimize(-cp.log_det(variable_x)), constraints)
        reference.solve(solver=cp.CLARABEL, verbose=False)
        if reference.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or reference.value is None:
            return False
        return bool(candidate_objective <= reference.value + 3e-5 * max(1.0, abs(reference.value)))
    except Exception:
        return False
