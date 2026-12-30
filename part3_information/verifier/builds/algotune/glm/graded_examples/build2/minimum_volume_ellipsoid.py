import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("ellipsoid"), dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[0] < 2 or not np.all(np.isfinite(points)):
            return False
        n_points, dimension = points.shape
        X = np.asarray(solution["ellipsoid"].get("X"), dtype=float)
        Y = np.asarray(solution["ellipsoid"].get("Y"), dtype=float)
        objective_value = float(solution["objective_value"])
        if X.shape != (dimension, dimension) or Y.shape != (dimension,):
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)) or not np.isfinite(objective_value):
            return False
        if not np.allclose(X, X.T, rtol=1e-6, atol=1e-8):
            return False
        if np.min(np.linalg.eigvalsh(X)) <= 1e-9 * (1.0 + np.linalg.norm(X)):
            return False
        constraints_norm = np.linalg.norm(points @ X.T + Y, axis=1)
        if np.max(constraints_norm) > 1.0 + 2e-5:
            return False
        computed_objective = -np.linalg.slogdet(X)[1]
        if not np.isfinite(computed_objective) or abs(objective_value - computed_objective) > 1e-5 * (1.0 + abs(computed_objective)):
            return False

        variable_X = cp.Variable((dimension, dimension), symmetric=True)
        variable_Y = cp.Variable(dimension)
        constraints = [cp.SOC(1.0, variable_X @ points[i] + variable_Y) for i in range(n_points)]
        optimal_problem = cp.Problem(cp.Minimize(-cp.log_det(variable_X)), constraints)
        optimal_problem.solve(solver=cp.CLARABEL, verbose=False)
        if optimal_problem.status not in ("optimal", "optimal_inaccurate") or optimal_problem.value is None:
            return False
        best_objective = float(optimal_problem.value)
        return computed_objective <= best_objective + 1e-4 * (1.0 + abs(best_objective))
    except Exception:
        return False
