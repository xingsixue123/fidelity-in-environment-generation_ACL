import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        X = np.asarray(solution["ellipsoid"]["X"], dtype=float)
        Y = np.asarray(solution["ellipsoid"]["Y"], dtype=float)
        n, d = points.shape
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not all(np.all(np.isfinite(a)) for a in (points, X, Y)):
            return False
        scale = max(1.0, float(np.max(np.abs(X), initial=0.0)))
        if not np.allclose(X, X.T, rtol=1e-6, atol=1e-7 * scale):
            return False
        X = (X + X.T) * 0.5
        if np.linalg.eigvalsh(X).min() <= 1e-9 * scale:
            return False
        norms = np.linalg.norm(points @ X + Y, axis=1)
        if np.any(norms > 1.0 + 3e-5):
            return False
        sign, logdet = np.linalg.slogdet(X)
        if sign <= 0:
            return False
        actual = float(-logdet)
        claimed = float(solution["objective_value"])
        if not np.isfinite(claimed) or not np.isclose(claimed, actual, rtol=3e-5, atol=3e-5):
            return False
        variable_X = cp.Variable((d, d), symmetric=True)
        variable_Y = cp.Variable(d)
        constraints = [cp.SOC(1, variable_X @ points[i] + variable_Y) for i in range(n)]
        model = cp.Problem(cp.Minimize(-cp.log_det(variable_X)), constraints)
        model.solve(solver=cp.CLARABEL, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or model.value is None:
            return False
        return bool(actual <= float(model.value) + 5e-5 * max(1.0, abs(float(model.value))))
    except Exception:
        return False
