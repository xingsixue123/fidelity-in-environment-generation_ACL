import numpy as np
import cvxpy as cp


def _optimal_objective(P):
    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    cons = [cp.SOC(1, X @ P[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None:
        raise RuntimeError("reference failed")
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem["points"], dtype=float)
        if P.ndim != 2:
            return False
        n, d = P.shape
        if n == 0 or not np.all(np.isfinite(P)):
            return False
        if not isinstance(solution, dict) or "ellipsoid" not in solution:
            return False
        obj = float(solution["objective_value"])
        ell = solution["ellipsoid"]
        if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
            return False
        X = np.asarray(ell["X"], dtype=float)
        Y = np.asarray(ell["Y"], dtype=float)
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))) or not np.isfinite(obj):
            return False
        # X must be symmetric positive definite.
        if np.max(np.abs(X - X.T)) > 1e-7 * max(1.0, np.max(np.abs(X))):
            return False
        try:
            ev = np.linalg.eigvalsh((X + X.T) / 2.0)
        except np.linalg.LinAlgError:
            return False
        if np.min(ev) <= 0:
            return False
        sign, logdet = np.linalg.slogdet(X)
        if sign <= 0 or not np.isfinite(logdet):
            return False
        # The reported objective is -log det X.
        if abs(obj - (-logdet)) > 1e-6 * max(1.0, abs(obj)):
            return False
        # Feasibility: ||X a_i + Y|| <= 1 for every point.
        norms = np.linalg.norm(X @ P.T + Y[:, None], axis=0)
        if np.max(norms) > 1.0 + 1e-5:
            return False
        # Optimality against the convex reference.
        opt = _optimal_objective(P)
        return bool(abs(obj - opt) <= 1e-4 * max(1.0, abs(opt)))
    except Exception:
        return False
