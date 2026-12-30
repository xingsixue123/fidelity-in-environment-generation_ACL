import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or "objective_value" not in solution or type(solution.get("ellipsoid")) is not dict:
            return False
        ellipsoid = solution["ellipsoid"]
        if "X" not in ellipsoid or "Y" not in ellipsoid:
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2:
            return False
        d = points.shape[1]
        raw_X = ellipsoid["X"]
        raw_Y = ellipsoid["Y"]
        if not isinstance(raw_X, (list, tuple)) and type(raw_X) is not np.ndarray:
            return False
        if not isinstance(raw_Y, (list, tuple)) and type(raw_Y) is not np.ndarray:
            return False
        array_X = np.asarray(raw_X)
        array_Y = np.asarray(raw_Y)
        if array_X.shape != (d, d) or array_Y.shape != (d,) or array_X.dtype.kind not in "biuf" or array_Y.dtype.kind not in "biuf":
            return False
        X = np.asarray(array_X, dtype=float)
        Y = np.asarray(array_Y, dtype=float)
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)):
            return False
        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
            return False
        symmetric = (X + X.T) * 0.5
        if np.min(np.linalg.eigvalsh(symmetric)) < -1e-8:
            return False
        mapped = points @ X.T + Y
        if np.any(np.linalg.norm(mapped, axis=1) > 1.0 + 1e-8):
            return False
        sign, log_determinant = np.linalg.slogdet(symmetric)
        if sign <= 0 or not np.isfinite(log_determinant):
            return False
        reported = solution["objective_value"]
        if isinstance(reported, (bool, np.bool_)) or not isinstance(reported, (int, float, np.integer, np.floating)):
            return False
        objective = float(reported)
        computed = -float(log_determinant)
        if not np.isfinite(objective) or not np.isclose(objective, computed, rtol=1e-5, atol=1e-8):
            return False
        variable_X = cp.Variable((d, d), symmetric=True)
        variable_Y = cp.Variable(d)
        constraints = [cp.SOC(1, variable_X @ point + variable_Y) for point in points]
        model = cp.Problem(cp.Minimize(-cp.log_det(variable_X)), constraints)
        model.solve(solver=cp.CLARABEL, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or model.value is None or not np.isfinite(model.value):
            return False
        reference = float(model.value)
        return abs(objective - reference) <= 0.01 * abs(reference) + 1e-8
    except Exception:
        return False
