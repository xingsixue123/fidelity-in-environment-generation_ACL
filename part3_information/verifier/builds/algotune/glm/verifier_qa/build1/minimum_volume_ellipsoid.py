import cvxpy as cp
import numpy as np


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or "objective_value" not in solution or not isinstance(solution.get("ellipsoid"), dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        X = np.asarray(solution["ellipsoid"]["X"], dtype=float)
        Y = np.asarray(solution["ellipsoid"]["Y"], dtype=float)
        objective = float(solution["objective_value"])
        d = points.shape[1]
        if X.shape != (d, d) or Y.shape != (d,) or not np.isfinite(X).all() or not np.isfinite(Y).all() or not np.isfinite(objective):
            return False
        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8) or np.linalg.eigvalsh(X).min() < -1e-8:
            return False
        if not np.all(np.linalg.norm(points @ X.T + Y, axis=1) <= 1.0 + 1e-8):
            return False
        det = np.linalg.det(X)
        if det <= 0.0:
            return False
        recomputed = -float(np.log(det))
        if abs(objective - recomputed) > 1e-8 + 1e-5 * abs(recomputed):
            return False
        variable = cp.Variable((d, d), symmetric=True)
        center = cp.Variable(d)
        constraints = [cp.SOC(1.0, variable @ points[i] + center) for i in range(len(points))]
        reference_problem = cp.Problem(cp.Minimize(-cp.log_det(variable)), constraints)
        reference_problem.solve(solver=cp.CLARABEL, verbose=False)
        if reference_problem.status not in ("optimal", "optimal_inaccurate"):
            return False
        return abs(objective - reference_problem.value) <= 0.01 * abs(reference_problem.value) + 1e-8
    except Exception:
        return False
