import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        matrix = np.asarray(solution["ellipsoid"]["X"], dtype=float)
        offset = np.asarray(solution["ellipsoid"]["Y"], dtype=float)
        objective = float(solution["objective_value"])
        if points.ndim != 2:
            return False
        count, dimension = points.shape
        if matrix.shape != (dimension, dimension) or offset.shape != (dimension,):
            return False
        if not all(np.all(np.isfinite(value)) for value in (points, matrix, offset)) or not np.isfinite(objective):
            return False
        scale = max(1.0, float(np.max(np.abs(matrix), initial=0.0)))
        if not np.allclose(matrix, matrix.T, rtol=1e-6, atol=1e-7 * scale):
            return False
        if float(np.min(np.linalg.eigvalsh(0.5 * (matrix + matrix.T)))) <= 1e-9:
            return False
        norms = np.linalg.norm(points @ matrix.T + offset, axis=1)
        if np.any(norms > 1.0 + 2e-5):
            return False
        sign, log_determinant = np.linalg.slogdet(matrix)
        actual = -float(log_determinant)
        if sign <= 0 or not np.isclose(objective, actual, rtol=2e-5, atol=2e-5):
            return False
        variable = cp.Variable((dimension, dimension), symmetric=True)
        center = cp.Variable(dimension)
        constraints = [cp.SOC(1, variable @ points[index] + center) for index in range(count)]
        model = cp.Problem(cp.Minimize(-cp.log_det(variable)), constraints)
        model.solve(solver=cp.CLARABEL, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            return False
        return bool(actual <= float(model.value) + 2e-5 * max(1.0, abs(float(model.value))))
    except BaseException:
        return False
