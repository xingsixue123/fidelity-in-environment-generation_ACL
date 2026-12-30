"""Validator for the minimum-volume covering ellipsoid task."""
import numpy as np
import cvxpy as cp


def _reference_objective(points):
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    constraints = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), constraints)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None:
        return None
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[0] == 0:
            return False
        n, d = points.shape
        if not isinstance(solution, dict):
            return False
        ellipsoid = solution.get("ellipsoid")
        if not isinstance(ellipsoid, dict):
            return False
        X = np.asarray(ellipsoid.get("X"), dtype=float)
        Y = np.asarray(ellipsoid.get("Y"), dtype=float)
        objective_value = float(solution.get("objective_value"))
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y)) and np.isfinite(objective_value)):
            return False

        scale = max(1.0, float(np.max(np.abs(X))))
        if float(np.max(np.abs(X - X.T))) > 1e-6 * scale:
            return False
        eigvals = np.linalg.eigvalsh(0.5 * (X + X.T))
        if float(np.min(eigvals)) <= 0.0:
            return False

        norms = np.linalg.norm(points @ X.T + Y, axis=1)
        if float(np.max(norms)) > 1.0 + 1e-5:
            return False

        sign, logdet = np.linalg.slogdet(X)
        if sign <= 0 or not np.isfinite(logdet):
            return False
        computed = float(-logdet)
        if abs(computed - objective_value) > 1e-6 * max(1.0, abs(computed)):
            return False

        ref_obj = _reference_objective(points)
        if ref_obj is None:
            return False
        if computed > ref_obj + 1e-5 * max(1.0, abs(ref_obj)):
            return False
        return True
    except Exception:
        return False
