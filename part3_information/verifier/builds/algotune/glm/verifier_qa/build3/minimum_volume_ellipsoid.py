import numbers

import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("ellipsoid"), dict) or "objective_value" not in solution:
            return False
        ellipsoid = solution["ellipsoid"]
        if not all(k in ellipsoid for k in ("X", "Y")):
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2:
            return False
        n, dimension = points.shape
        x = np.asarray(ellipsoid["X"], dtype=float)
        y = np.asarray(ellipsoid["Y"], dtype=float)
        objective_value = solution["objective_value"]
        if not isinstance(objective_value, (numbers.Real, np.number)):
            return False
        if x.shape != (dimension, dimension) or y.shape != (dimension,) or not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
            return False
        if not np.allclose(x, x.T, rtol=1e-5, atol=1e-8) or np.min(np.linalg.eigvalsh((x + x.T) / 2)) < -1e-8:
            return False
        violations = np.linalg.norm(points @ x.T + y, axis=1)
        if np.any(violations > 1.0 + 1e-8):
            return False
        objective = float(solution["objective_value"])
        if not np.isfinite(objective):
            return False
        determinant = float(np.linalg.det((x + x.T) / 2))
        if determinant <= 0:
            return False
        recomputed = -float(np.log(determinant))
        if not np.isclose(objective, recomputed, rtol=1e-5, atol=1e-8):
            return False
        x_variable = cp.Variable((dimension, dimension), symmetric=True)
        y_variable = cp.Variable((dimension,))
        constraints = [cp.SOC(1.0, x_variable @ points[i] + y_variable) for i in range(n)]
        reference = cp.Problem(cp.Minimize(-cp.log_det(x_variable)), constraints)
        reference.solve(solver=cp.CLARABEL, verbose=False)
        if reference.status not in ("optimal", "optimal_inaccurate") or reference.value is None:
            return False
        return abs(objective - float(reference.value)) <= 0.01 * abs(float(reference.value)) + 1e-8
    except Exception:
        return False
