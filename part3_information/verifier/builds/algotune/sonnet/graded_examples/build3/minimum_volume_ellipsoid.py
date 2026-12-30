import numpy as np

FEAS_TOL = 1e-6      # allowed violation of |X a_i + Y| <= 1
OBJ_RTOL = 1e-5      # allowed (relative to max(1, |opt|)) gap to the optimal objective
SYM_TOL = 1e-6       # allowed asymmetry of X (relative to max(1, max|X|))


def _as_float_array(x):
    a = np.asarray(x)
    if a.dtype.kind not in "iuf":
        raise ValueError("not a real numeric array")
    return a.astype(np.float64)


def _khachiyan_opt(P, iters=200000, tol=1e-12):
    """Fallback optimal objective (-log det X) via Khachiyan's algorithm on the lifted points."""
    n, d = P.shape
    Q = np.vstack([P.T, np.ones((1, n))])
    m = d + 1
    u = np.full(n, 1.0 / n)
    for _ in range(iters):
        V = (Q * u) @ Q.T
        g = np.einsum("ij,ij->j", Q, np.linalg.solve(V, Q))
        j = int(np.argmax(g))
        if g[j] <= m * (1 + tol):
            break
        step = (g[j] - m) / (m * (g[j] - 1.0))
        u *= (1 - step)
        u[j] += step
    c = P.T @ u
    S = ((P - c).T * u) @ (P - c)
    # ellipsoid (v-c)^T (S^{-1}/d) (v-c) <= 1 ; X = (S d)^{-1/2}
    sign, ld = np.linalg.slogdet(S * d)
    return 0.5 * ld


def _reference_objective(P):
    n, d = P.shape
    try:
        import cvxpy as cp
        X = cp.Variable((d, d), symmetric=True)
        Y = cp.Variable((d,))
        cons = [cp.SOC(1, X @ P[i] + Y) for i in range(n)]
        prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
        prob.solve(solver=cp.CLARABEL, verbose=False)
        if prob.status in ("optimal", "optimal_inaccurate") and prob.value is not None and np.isfinite(prob.value):
            return float(prob.value)
    except Exception:
        pass
    return float(_khachiyan_opt(P))


def _is_solution_impl(problem, solution) -> bool:
    try:
        P = _as_float_array(problem["points"])
        if P.ndim != 2:
            return False
        n, d = P.shape

        if not isinstance(solution, dict):
            return False
        ell = solution.get("ellipsoid")
        if not isinstance(ell, dict) or "objective_value" not in solution:
            return False
        ov = solution["objective_value"]
        if isinstance(ov, (bool, np.bool_)) or not isinstance(ov, (int, float, np.integer, np.floating)):
            ov = np.asarray(ov)
            if ov.shape != () or ov.dtype.kind not in "iuf":
                return False
        ov = float(ov)
        X = _as_float_array(ell["X"])
        Y = _as_float_array(ell["Y"])
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not (np.isfinite(ov) and np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
            return False

        # symmetric positive definite X
        scale = max(1.0, float(np.max(np.abs(X))))
        if np.max(np.abs(X - X.T)) > SYM_TOL * scale:
            return False
        Xs = 0.5 * (X + X.T)
        ev = np.linalg.eigvalsh(Xs)
        if not (ev[0] > 1e-9 * max(1.0, ev[-1]) and ev[0] > 0):
            return False
        logdet = float(np.sum(np.log(ev)))
        obj_x = -logdet

        # covering: |X a_i + Y| <= 1
        norms = np.linalg.norm(P @ X.T + Y, axis=1)
        if not np.all(norms <= 1.0 + FEAS_TOL):
            return False

        opt = _reference_objective(P)
        tol = OBJ_RTOL * max(1.0, abs(opt))
        # the ellipsoid must be (near) minimum volume and the reported objective value must be (near) optimal
        if obj_x > opt + tol:
            return False
        if obj_x < opt - tol - 2.0 * d * FEAS_TOL:  # cannot beat the optimum (up to the feasibility tolerance)
            return False
        if abs(ov - opt) > tol:
            return False
        return True
    except Exception:
        return False


# --- BLAS oversubscription on busy many-core machines can make dense linear algebra orders of magnitude slower;
# run the check on a single BLAS thread when threadpoolctl (a scikit-learn dependency) is available.
try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None


def _single_thread():
    import contextlib
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        with _single_thread():
            return bool(_is_solution_impl(problem, solution))
    except Exception:
        return False
