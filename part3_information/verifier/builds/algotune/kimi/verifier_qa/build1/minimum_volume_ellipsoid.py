import cvxpy as cp
import numpy as np


def _array(value):
    if type(value) is np.ndarray:
        return value.astype(float, copy=False)
    if isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=float)
    raise TypeError


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "objective_value" not in solution or type(solution.get("ellipsoid")) is not dict:
            return False
        ellipsoid = solution["ellipsoid"]
        if "X" not in ellipsoid or "Y" not in ellipsoid:
            return False
        points = np.asarray(problem["points"], dtype=float)
        x = _array(ellipsoid["X"])
        y = _array(ellipsoid["Y"])
        objective = float(solution["objective_value"])
        count, dimension = points.shape
        if x.shape != (dimension, dimension) or y.shape != (dimension,):
            return False
        if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)) or not np.isfinite(objective):
            return False
        if not np.allclose(x, x.T, rtol=1e-5, atol=1e-8):
            return False
        symmetric_x = (x + x.T) / 2.0
        if float(np.min(np.linalg.eigvalsh(symmetric_x))) < -1e-8:
            return False
        mapped = points @ x.T + y
        if np.any(np.linalg.norm(mapped, axis=1) > 1.0 + 1e-8):
            return False
        sign, logdet = np.linalg.slogdet(x)
        if sign <= 0 or not np.isclose(objective, -logdet, rtol=1e-5, atol=1e-8):
            return False
        variable_x = cp.Variable((dimension, dimension), symmetric=True)
        variable_y = cp.Variable(dimension)
        constraints = [cp.SOC(1, variable_x @ points[i] + variable_y) for i in range(count)]
        model = cp.Problem(cp.Minimize(-cp.log_det(variable_x)), constraints)
        model.solve(solver=cp.CLARABEL, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or not np.isfinite(model.value):
            return False
        reference = float(model.value)
        return bool(abs(objective - reference) <= 0.01 * abs(reference) + 1e-8)
    except Exception:
        return False
