import numpy as np
import cvxpy as cp
from _validator_common import is_matrix, is_vector


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or not np.all(np.isfinite(points)):
            return False
        d = points.shape[1]
        ellipsoid = solution.get("ellipsoid")
        if not isinstance(ellipsoid, dict):
            return False
        X, Y = ellipsoid.get("X"), ellipsoid.get("Y")
        if not is_matrix(X, d, d) or not is_vector(Y, d):
            return False
        X = np.asarray(X, dtype=float)
        Y = np.asarray(Y, dtype=float)
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)):
            return False
        if np.max(np.abs(X - X.T)) > 1e-5 * max(1.0, np.max(np.abs(X))) + 1e-8:
            return False
        X = (X + X.T) / 2
        eigenvalues = np.linalg.eigvalsh(X)
        if np.min(eigenvalues) < -1e-8:
            return False
        transformed = points @ X.T + Y
        if np.any(np.linalg.norm(transformed, axis=1) > 1 + 1e-8):
            return False
        objective = solution.get("objective_value")
        if not isinstance(objective, (int, float, np.integer, np.floating)) or not np.isfinite(objective):
            return False
        determinant = np.linalg.det(X)
        if determinant <= 0:
            return False
        expected = -float(np.log(determinant))
        if abs(objective - expected) > 1e-5 * max(abs(expected), 1.0) + 1e-8:
            return False
        Xvar = cp.Variable((d, d), symmetric=True)
        Yvar = cp.Variable(d)
        constraints = [cp.SOC(1, Xvar @ points[i] + Yvar) for i in range(points.shape[0])]
        ref_problem = cp.Problem(cp.Minimize(-cp.log_det(Xvar)), constraints)
        ref_problem.solve(solver=cp.CLARABEL, verbose=False)
        if ref_problem.status not in ("optimal", "optimal_inaccurate") or ref_problem.value is None:
            return False
        return abs(objective - float(ref_problem.value)) <= 0.01 * abs(float(ref_problem.value)) + 1e-8
    except Exception:
        return False
