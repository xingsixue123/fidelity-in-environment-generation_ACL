"""Validator for the minimum-volume covering ellipsoid task."""
import numpy as np
import cvxpy as cp


def _reference_objective(problem):
    points = np.asarray(problem["points"], dtype=float)
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    constraints = []
    for i in range(n):
        constraints.append(cp.SOC(1, X @ points[i] + Y))
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), constraints)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None:
        return None
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2:
            return False
        n, d = points.shape

        params = solution["ellipsoid"]
        X = np.asarray(params["X"], dtype=float)
        Y = np.asarray(params["Y"], dtype=float).reshape(-1)
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
            return False

        scale = max(1.0, float(np.max(np.abs(points))))
        if np.max(np.abs(X - X.T)) > 1e-6 * max(1.0, float(np.linalg.norm(X))):
            return False

        # Symmetric positive definite.
        eigvals = np.linalg.eigvalsh((X + X.T) / 2.0)
        if np.min(eigvals) <= 0:
            return False

        # Containment: ||X a_i + Y|| <= 1.
        norms = np.linalg.norm(points @ X.T + Y[None, :], axis=1)
        if np.max(norms) > 1.0 + 1e-4 * max(1.0, scale):
            return False

        sign, logdet = np.linalg.slogdet(X)
        if sign != 1 or not np.isfinite(logdet):
            return False
        obj = float(-logdet)

        declared = float(solution["objective_value"])
        if abs(declared - obj) > 1e-5 * max(1.0, abs(obj)):
            return False

        ref = _reference_objective(problem)
        if ref is None or not np.isfinite(ref):
            return False
        # A feasible ellipsoid has objective >= optimum.
        return obj <= ref + 1e-3 * max(1.0, abs(ref)) + 1e-4
    except Exception:
        return False
