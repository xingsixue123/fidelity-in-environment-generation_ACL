import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "objective_value" not in solution or "ellipsoid" not in solution:
            return False
        points = np.asarray(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[0] == 0 or points.shape[1] == 0:
            return False
        if not np.all(np.isfinite(points)):
            return False
        ellipsoid = solution["ellipsoid"]
        if not isinstance(ellipsoid, dict) or "X" not in ellipsoid or "Y" not in ellipsoid:
            return False
        x = np.asarray(ellipsoid["X"], dtype=float)
        y = np.asarray(ellipsoid["Y"], dtype=float)
        d = points.shape[1]
        if x.shape != (d, d) or y.shape != (d,):
            return False
        if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
            return False
        try:
            objective = float(solution["objective_value"])
        except Exception:
            return False
        if not np.isfinite(objective):
            return False

        if not np.allclose(x, x.T, rtol=1e-5, atol=1e-8):
            return False
        eigenvalues = np.linalg.eigvalsh((x + x.T) / 2.0)
        if np.any(eigenvalues < -1e-8):
            return False
        norms = np.linalg.norm(points @ x.T + y[None, :], axis=1)
        if np.any(norms > 1.0 + 1e-8):
            return False
        sign, logdet = np.linalg.slogdet(x)
        if sign <= 0:
            return False
        reported_check = -float(logdet)
        if abs(objective - reported_check) > 1e-8 + 1e-5 * abs(reported_check):
            return False

        import cvxpy as cp

        xv = cp.Variable((d, d), symmetric=True)
        yv = cp.Variable(d)
        constraints = [cp.SOC(1, xv @ points[i] + yv) for i in range(points.shape[0])]
        ref_problem = cp.Problem(cp.Minimize(-cp.log_det(xv)), constraints)
        ref_problem.solve(solver=cp.CLARABEL, verbose=False)
        if ref_problem.status not in ("optimal", "optimal_inaccurate"):
            return False
        ref_obj = float(ref_problem.value)
        if not np.isfinite(ref_obj):
            return False
        return bool(abs(objective - ref_obj) <= 0.01 * abs(ref_obj) + 1e-8)
    except Exception:
        return False
