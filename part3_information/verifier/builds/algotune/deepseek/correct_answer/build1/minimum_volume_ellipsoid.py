import numpy as np
import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or len(points) == 0 or points.shape[1] == 0:
            return False
        if not np.all(np.isfinite(points)):
            return False
        n, d = points.shape
        if not isinstance(solution, dict) or "ellipsoid" not in solution:
            return False
        ell = solution["ellipsoid"]
        if not isinstance(ell, dict):
            return False
        x = np.asarray(ell["X"], dtype=float)
        y = np.asarray(ell["Y"], dtype=float).ravel()
        objective = float(solution["objective_value"])
        if x.shape != (d, d) or y.shape != (d,):
            return False
        if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y)) and np.isfinite(objective)):
            return False
        scale = max(1.0, float(np.max(np.abs(x))))
        if np.linalg.norm(x - x.T, "fro") > 1e-6 * scale:
            return False
        x = 0.5 * (x + x.T)
        eigenvalues = np.linalg.eigvalsh(x)
        if np.min(eigenvalues) <= 1e-10 * max(1.0, float(np.max(np.abs(eigenvalues)))):
            return False
        sign, logdet = np.linalg.slogdet(x)
        if sign <= 0 or not np.isfinite(logdet):
            return False
        computed = float(-logdet)
        if abs(objective - computed) > 1e-5 * max(1.0, abs(computed)) + 1e-6:
            return False
        rad = np.linalg.norm(points @ x + y[None, :], axis=1)
        if np.any(rad > 1.0 + 1e-4):
            return False
        xv = cp.Variable((d, d), symmetric=True)
        yv = cp.Variable(d)
        constraints = [cp.norm(points @ xv + yv[None, :], axis=1) <= 1.0]
        prob = cp.Problem(cp.Minimize(-cp.log_det(xv)), constraints)
        prob.solve(solver=cp.CLARABEL, verbose=False)
        if prob.status not in ("optimal", "optimal_inaccurate"):
            return False
        reference = float(prob.value)
        if not np.isfinite(reference):
            return False
        return computed <= reference + 1e-4 * max(1.0, abs(reference)) + 1e-6
    except Exception:
        return False
