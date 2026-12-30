import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or len(points) == 0 or points.shape[1] == 0 or not np.all(np.isfinite(points)):
            return False
        n, d = points.shape
        if not isinstance(solution, dict) or not isinstance(solution.get("ellipsoid"), dict):
            return False
        X = np.asarray(solution["ellipsoid"]["X"], dtype=float)
        Y = np.asarray(solution["ellipsoid"]["Y"], dtype=float).reshape(-1)
        claimed = float(solution["objective_value"])
        if X.shape != (d, d) or Y.size != d or not np.isfinite(claimed):
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)):
            return False
        sym = (X + X.T) / 2.0
        scale_x = max(1.0, float(np.linalg.norm(X, ord="fro")))
        if np.linalg.norm(X - sym, ord="fro") > 1e-6 * scale_x:
            return False
        eig = np.linalg.eigvalsh(sym)
        if np.min(eig) <= 1e-9 * scale_x:
            return False
        norms = np.linalg.norm(points @ sym.T + Y[None, :], axis=1)
        if np.any(norms > 1.0 + 1e-6):
            return False
        sign, logdet = np.linalg.slogdet(sym)
        if sign <= 0:
            return False
        objective = float(-logdet)
        if abs(objective - claimed) > 1e-5 * max(1.0, abs(objective), abs(claimed)):
            return False

        Xv = cp.Variable((d, d), symmetric=True)
        Yv = cp.Variable(d)
        constraints = [cp.SOC(1, Xv @ points[i] + Yv) for i in range(n)]
        prob = cp.Problem(cp.Minimize(-cp.log_det(Xv)), constraints)
        prob.solve(solver=cp.CLARABEL, verbose=False)
        if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None or not np.isfinite(prob.value):
            return False
        opt = float(prob.value)
        return objective <= opt + 1e-5 * max(1.0, abs(opt))
    except Exception:
        return False
