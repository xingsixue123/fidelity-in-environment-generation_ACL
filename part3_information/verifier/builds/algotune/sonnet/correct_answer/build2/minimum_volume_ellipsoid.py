import numpy as np


def _reference_objective(P):
    import cvxpy as cp
    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), [cp.norm(P @ X + Y[None, :], axis=1) <= 1])
    prob.solve(solver=cp.CLARABEL)
    if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None:
        return None
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem["points"], dtype=np.float64)
        if P.ndim != 2 or not np.all(np.isfinite(P)):
            return False
        n, d = P.shape
        if not isinstance(solution, dict) or "objective_value" not in solution or "ellipsoid" not in solution:
            return False
        ell = solution["ellipsoid"]
        if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
            return False
        for v in (solution["objective_value"], ell["X"], ell["Y"]):
            if v is None or isinstance(v, (str, bytes, dict)):
                return False
        obj = np.asarray(solution["objective_value"])
        X = np.asarray(ell["X"])
        Y = np.asarray(ell["Y"])
        if obj.dtype.kind not in "iuf" or X.dtype.kind not in "iuf" or Y.dtype.kind not in "iuf":
            return False
        obj = float(obj.astype(np.float64).ravel()[0]) if obj.size == 1 else None
        X = X.astype(np.float64)
        Y = Y.astype(np.float64)
        if obj is None or not np.isfinite(obj) or X.shape != (d, d):
            return False
        Y = Y.ravel() if Y.size == d else None
        if Y is None or not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)):
            return False
        xs = max(1.0, float(np.max(np.abs(X))))
        # X symmetric positive definite
        if np.max(np.abs(X - X.T)) > 1e-6 * xs:
            return False
        Xs = 0.5 * (X + X.T)
        w = np.linalg.eigvalsh(Xs)
        if w[0] <= 0:
            return False
        # containment: |X a_i + Y| <= 1 for all points
        norms = np.linalg.norm(P @ Xs + Y[None, :], axis=1)
        mx = float(norms.max())
        if mx > 1.0 + 1e-6:
            return False
        # actual objective (-log det X); a tiny constraint violation is charged by rescaling the ellipsoid
        f_true = float(-np.sum(np.log(w))) + d * float(np.log(max(mx, 1.0)))
        # the reported objective value must be the value attained by the reported ellipsoid
        f_rep = float(-np.sum(np.log(w)))
        if abs(obj - f_rep) > 1e-4 * max(1.0, abs(f_rep)):
            return False
        f_opt = _reference_objective(P)
        if f_opt is None:
            return False
        return bool(f_true <= f_opt + 1e-4 * max(1.0, abs(f_opt)))
    except Exception:
        return False
