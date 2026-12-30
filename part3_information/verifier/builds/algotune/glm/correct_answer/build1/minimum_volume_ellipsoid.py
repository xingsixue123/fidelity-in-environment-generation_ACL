import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[0] < 2 or not np.all(np.isfinite(points)):
            return False
        dimension = points.shape[1]
        ellipsoid = solution.get("ellipsoid")
        if not isinstance(ellipsoid, dict):
            return False
        matrix = np.asarray(ellipsoid["X"], dtype=float)
        shift = np.asarray(ellipsoid["Y"], dtype=float).ravel()
        if matrix.shape != (dimension, dimension) or shift.shape != (dimension,):
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(shift)):
            return False
        if not np.allclose(matrix, matrix.T, rtol=1e-6, atol=1e-7):
            return False
        eigenvalues = np.linalg.eigvalsh(0.5 * (matrix + matrix.T))
        if np.min(eigenvalues) <= -1e-7 * max(1.0, float(np.max(np.abs(eigenvalues)))):
            return False
        violations = np.linalg.norm(points @ matrix + shift[None, :], axis=1)
        if np.any(violations > 1.0 + 1e-5):
            return False
        sign, logdet = np.linalg.slogdet(matrix)
        if sign <= 0:
            return False
        computed = -float(logdet)
        declared = float(solution["objective_value"])
        if abs(declared - computed) > 1e-5 * max(1.0, abs(computed)):
            return False
        variable_matrix = cp.Variable((dimension, dimension), symmetric=True)
        variable_shift = cp.Variable(dimension)
        constraints = [cp.norm(points @ variable_matrix + variable_shift[None, :], axis=1) <= 1]
        reference_problem = cp.Problem(cp.Minimize(-cp.log_det(variable_matrix)), constraints)
        reference_problem.solve(solver=cp.CLARABEL, verbose=False)
        if reference_problem.status not in {"optimal", "optimal_inaccurate"}:
            return False
        reference_value = float(reference_problem.value)
        return computed <= reference_value + 1e-4 * max(1.0, abs(reference_value))
    except Exception:
        return False
