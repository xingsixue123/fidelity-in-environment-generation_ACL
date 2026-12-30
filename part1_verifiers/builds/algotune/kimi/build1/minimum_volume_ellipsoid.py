import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        ellipsoid = solution["ellipsoid"]
        matrix = np.asarray(ellipsoid["X"], dtype=float)
        offset = np.asarray(ellipsoid["Y"], dtype=float)
        claimed_objective = float(solution["objective_value"])
        if points.ndim != 2:
            return False
        count, dimension = points.shape
        if matrix.shape != (dimension, dimension) or offset.shape != (dimension,):
            return False
        if not all(np.all(np.isfinite(array)) for array in (points, matrix, offset)) or not np.isfinite(claimed_objective):
            return False
        scale = max(1.0, float(np.max(np.abs(matrix))) if matrix.size else 1.0)
        if not np.allclose(matrix, matrix.T, rtol=1e-7, atol=1e-8 * scale):
            return False
        if np.linalg.eigvalsh((matrix + matrix.T) / 2).min() <= 0:
            return False
        norms = np.linalg.norm(points @ matrix.T + offset, axis=1)
        if np.any(norms > 1 + 2e-6):
            return False
        sign, log_determinant = np.linalg.slogdet(matrix)
        if sign <= 0:
            return False
        objective = -float(log_determinant)
        if not np.isclose(claimed_objective, objective, rtol=1e-5, atol=1e-6):
            return False
        variable = cp.Variable((dimension, dimension), symmetric=True)
        center = cp.Variable(dimension)
        constraints = [cp.SOC(1, variable @ points[index] + center) for index in range(count)]
        model = cp.Problem(cp.Minimize(-cp.log_det(variable)), constraints)
        model.solve(solver=cp.CLARABEL, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or model.value is None:
            return False
        return bool(objective <= float(model.value) + 2e-5 + 2e-5 * abs(float(model.value)))
    except Exception:
        return False
