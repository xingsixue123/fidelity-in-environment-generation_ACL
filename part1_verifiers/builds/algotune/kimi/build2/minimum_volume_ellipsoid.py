import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2:
            return False
        _, dimensions = points.shape
        ellipsoid = solution["ellipsoid"]
        x = np.asarray(ellipsoid["X"], dtype=float)
        y = np.asarray(ellipsoid["Y"], dtype=float)
        reported = float(solution["objective_value"])
        if x.shape != (dimensions, dimensions) or y.shape != (dimensions,):
            return False
        if not np.isfinite(reported) or not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
            return False
        scale = max(1.0, float(np.linalg.norm(x)))
        if not np.allclose(x, x.T, rtol=1e-6, atol=1e-7 * scale):
            return False
        x = (x + x.T) / 2
        try:
            np.linalg.cholesky(x)
        except np.linalg.LinAlgError:
            return False
        distances = np.linalg.norm(points @ x.T + y, axis=1)
        if np.any(distances > 1 + 2e-6):
            return False
        sign, log_determinant = np.linalg.slogdet(x)
        if sign <= 0:
            return False
        objective = float(-log_determinant)
        if not np.isclose(reported, objective, rtol=1e-5, atol=1e-5):
            return False
        variable_x = cp.Variable((dimensions, dimensions), symmetric=True)
        variable_y = cp.Variable(dimensions)
        constraints = [cp.SOC(1, variable_x @ point + variable_y) for point in points]
        model = cp.Problem(cp.Minimize(-cp.log_det(variable_x)), constraints)
        model.solve(solver=cp.CLARABEL, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            return False
        reference_objective = float(model.value)
        return objective <= reference_objective + 2e-5 * max(1.0, abs(reference_objective))
    except BaseException:
        return False
