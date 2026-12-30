import numpy as np

_FEAS_TOL = 1e-6     # allowed violation of |X a_i + Y| <= 1
_OBJ_RTOL = 1e-5     # allowed excess of -log det X over the optimum (relative to max(1,|opt|))


def _optimal_objective(points):
    """Optimal value of  min -log det X  s.t. |X a_i + Y| <= 1  (CVXPY / Clarabel, as in the reference)."""
    import cvxpy as cp
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    cons = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate") or X.value is None:
        raise RuntimeError("reference solve failed")
    Xv = 0.5 * (X.value + X.value.T)
    sign, ld = np.linalg.slogdet(Xv)
    return float(-ld), float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        P = np.asarray(problem["points"], dtype=float)
        if P.ndim != 2 or not np.all(np.isfinite(P)):
            return False
        n, d = P.shape
        if not isinstance(solution, dict) or "objective_value" not in solution or "ellipsoid" not in solution:
            return False
        ell = solution["ellipsoid"]
        if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
            return False
        ov = solution["objective_value"]
        if isinstance(ov, (bool, np.bool_)):
            return False
        ov = float(ov)
        if not np.isfinite(ov):
            return False
        Xa = np.asarray(ell["X"])
        Ya = np.asarray(ell["Y"])
        if Xa.dtype.kind not in "fiu" or Ya.dtype.kind not in "fiu":
            return False
        X = Xa.astype(float)
        Y = Ya.astype(float)
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
            return False

        # symmetric positive definite
        scaleX = max(1.0, float(np.max(np.abs(X))))
        if np.max(np.abs(X - X.T)) > 1e-7 * scaleX:
            return False
        Xs = 0.5 * (X + X.T)
        w = np.linalg.eigvalsh(Xs)
        if not w.min() > 0:
            return False

        # every point lies in the ellipsoid {v : |X v + Y| <= 1}
        nr = np.linalg.norm(P @ X.T + Y, axis=1)
        if np.max(nr) > 1.0 + _FEAS_TOL:
            return False

        # the objective (log of the volume) is really -log det X and is reported correctly
        obj = float(-np.sum(np.log(w)))
        if abs(obj - ov) > 1e-5 * max(1.0, abs(obj)):
            return False

        # optimality: volume not larger than the optimal one
        opt, _ = _optimal_objective(P)
        if obj > opt + _OBJ_RTOL * max(1.0, abs(opt)):
            return False
        return True
    except Exception:
        return False
