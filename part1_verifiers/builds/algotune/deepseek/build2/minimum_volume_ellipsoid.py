import math
import warnings

import cvxpy as cp
import numpy as np


def _reference_objective(points):
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    constraints = [cp.SOC(1.0, X @ points[i] + Y) for i in range(n)]
    problem = cp.Problem(cp.Minimize(-cp.log_det(X)), constraints)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        problem.solve(solver=cp.CLARABEL, verbose=False)
    if problem.status not in ("optimal", "optimal_inaccurate") or problem.value is None:
        return None
    value = float(problem.value)
    return value if math.isfinite(value) else None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or len(points) == 0 or not np.all(np.isfinite(points)):
            return False
        n, d = points.shape

        ellipsoid = solution.get("ellipsoid")
        if not isinstance(ellipsoid, dict):
            return False
        X = np.asarray(ellipsoid.get("X"), dtype=float)
        Y = np.asarray(ellipsoid.get("Y"), dtype=float)
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)):
            return False
        sym_tol = 1e-7 * max(1.0, float(np.max(np.abs(X))))
        if not np.allclose(X, X.T, rtol=0.0, atol=sym_tol):
            return False
        eigenvalues = np.linalg.eigvalsh((X + X.T) / 2.0)
        if np.any(eigenvalues <= 0):
            return False
        norms = np.linalg.norm(points @ X.T + Y, axis=1)
        if np.any(norms > 1.0 + 2e-6):
            return False

        sign, logdet = np.linalg.slogdet(X)
        if sign <= 0 or not math.isfinite(float(logdet)):
            return False
        computed = float(-logdet)
        claimed = solution.get("objective_value")
        if not isinstance(claimed, (int, float, np.integer, np.floating)):
            return False
        claimed = float(claimed)
        if not math.isfinite(claimed):
            return False
        if abs(claimed - computed) > 1e-5 * max(1.0, abs(computed)):
            return False

        optimum = _reference_objective(points)
        if optimum is None:
            return False
        return computed <= optimum + 1e-5 * max(1.0, abs(optimum))
    except Exception:
        return False
