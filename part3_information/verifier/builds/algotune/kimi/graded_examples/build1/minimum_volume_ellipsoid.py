import numpy as np
import cvxpy as cp


def _reference_objective(points):
    n, d = points.shape
    x = cp.Variable((d, d), symmetric=True)
    y = cp.Variable(d)
    constraints = [cp.SOC(1, x @ points[i] + y) for i in range(n)]
    problem = cp.Problem(cp.Minimize(-cp.log_det(x)), constraints)
    problem.solve(solver=cp.CLARABEL, verbose=False)
    if problem.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or problem.value is None:
        raise ValueError("Optimization failed")
    return float(problem.value)


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        ellipsoid = solution["ellipsoid"]
        x = np.asarray(ellipsoid["X"], dtype=float)
        y = np.asarray(ellipsoid["Y"], dtype=float)
        claimed = float(solution["objective_value"])
        n, d = points.shape
        if x.shape != (d, d) or y.shape != (d,) or not np.isfinite(claimed):
            return False
        if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
            return False
        if not np.allclose(x, x.T, rtol=1e-6, atol=1e-7):
            return False
        scale = max(1.0, float(np.max(np.abs(x), initial=0.0)))
        if np.min(np.linalg.eigvalsh((x + x.T) * 0.5)) <= 1e-10 * scale:
            return False
        norms = np.linalg.norm(points @ x.T + y, axis=1)
        if np.any(norms > 1.0 + 1e-5):
            return False
        sign, log_determinant = np.linalg.slogdet(x)
        actual = float(-log_determinant)
        if sign <= 0 or not np.isclose(claimed, actual, rtol=1e-5, atol=1e-6):
            return False
        optimum = _reference_objective(points)
        return bool(actual <= optimum + 1e-5 * max(1.0, abs(optimum)))
    except Exception:
        return False
