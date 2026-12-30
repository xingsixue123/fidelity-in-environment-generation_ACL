import math
import warnings
import numpy as np


def _parse_real_1d(obj, expected_len: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        arr_raw = obj
    elif isinstance(obj, (list, tuple)):
        if len(obj) != expected_len:
            return None
        if expected_len == 0:
            return np.empty((0,), dtype=np.float64)
        arr_raw = np.asarray(obj)
    else:
        return None
    if arr_raw.ndim != 1 or arr_raw.shape[0] != expected_len:
        return None
    if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number) or np.issubdtype(arr_raw.dtype, np.complexfloating):
        return None
    arr = arr_raw.astype(np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def _parse_real_2d(obj, nrows: int, ncols: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        arr_raw = obj
    elif isinstance(obj, (list, tuple)):
        if len(obj) != nrows:
            return None
        if nrows == 0:
            return np.empty((0, ncols), dtype=np.float64)
        arr_raw = np.asarray(obj)
    else:
        return None
    if arr_raw.ndim != 2 or arr_raw.shape != (nrows, ncols):
        return None
    if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number) or np.issubdtype(arr_raw.dtype, np.complexfloating):
        return None
    arr = arr_raw.astype(np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def _mvee_wolfe_atwood(points: np.ndarray, tol: float = 1e-7, max_iter: int = 5000):
    """Fast dual Wolfe-Atwood solver for Minimum Volume Covering Ellipsoid (-log det X)."""
    n, d = points.shape
    if n < d + 1:
        return None
    Q = np.vstack([points.T, np.ones((1, n), dtype=np.float64)])  # (d+1, n)
    u = np.full(n, 1.0 / n, dtype=np.float64)
    M = (Q * u) @ Q.T
    try:
        H = np.linalg.inv(M)
    except np.linalg.LinAlgError:
        return None

    g = np.einsum("ij,jk,ik->i", Q.T, H, Q.T)
    converged = False
    for it in range(max_iter):
        j = int(np.argmax(g))
        max_g = float(g[j])
        pos_idx = np.flatnonzero(u > 1e-15)
        if pos_idx.size == 0:
            return None
        i = int(pos_idx[int(np.argmin(g[pos_idx]))])
        min_g = float(g[i])

        eps_plus = max_g / (d + 1.0) - 1.0
        eps_minus = 1.0 - min_g / (d + 1.0)
        if max(eps_plus, eps_minus) <= tol:
            converged = True
            break

        if eps_plus >= eps_minus:
            denom_step = (d + 1.0) * (max_g - 1.0)
            if denom_step <= 0.0:
                return None
            beta = (max_g - (d + 1.0)) / denom_step
            if beta <= 0.0 or beta >= 1.0:
                return None
            u = (1.0 - beta) * u
            u[j] += beta
            Hq = H @ Q[:, j]
            c = beta / (1.0 - beta + beta * max_g)
            H = (H - c * np.outer(Hq, Hq)) / (1.0 - beta)
            QtHq = Q.T @ Hq
            g = (g - c * (QtHq * QtHq)) / (1.0 - beta)
        else:
            beta_max = u[i] / (1.0 - u[i]) if u[i] < 1.0 else 1e12
            if min_g > 1.0:
                beta_opt = ((d + 1.0) - min_g) / ((d + 1.0) * (min_g - 1.0))
                beta = min(beta_opt, beta_max)
            else:
                beta = beta_max
            if beta <= 0.0:
                return None
            u = (1.0 + beta) * u
            u[i] = max(0.0, u[i] - beta)
            Hq = H @ Q[:, i]
            denom = 1.0 + beta - beta * min_g
            if denom <= 1e-15:
                return None
            c = beta / denom
            H = (H + c * np.outer(Hq, Hq)) / (1.0 + beta)
            QtHq = Q.T @ Hq
            g = (g + c * (QtHq * QtHq)) / (1.0 + beta)

        if (it + 1) % 200 == 0:
            u = np.maximum(u, 0.0)
            u /= np.sum(u)
            M = (Q * u) @ Q.T
            try:
                H = np.linalg.inv(M)
            except np.linalg.LinAlgError:
                return None
            g = np.einsum("ij,jk,ik->i", Q.T, H, Q.T)

    if not converged:
        return None

    c_vec = points.T @ u
    diff = points - c_vec
    S = (diff.T * u) @ diff
    S = 0.5 * (S + S.T)
    sign, logdet = np.linalg.slogdet(d * S)
    if sign <= 0.0 or not math.isfinite(logdet):
        return None
    try:
        S_inv = np.linalg.inv(d * S)
    except np.linalg.LinAlgError:
        return None
    r2 = float(np.max(np.einsum("ij,jk,ik->i", diff, S_inv, diff)))
    if not math.isfinite(r2) or r2 <= 0.0:
        return None
    # Feasible primal objective value corresponding to dual weights u
    return float(0.5 * logdet + 0.5 * d * math.log(max(1.0, r2)))


def _mvee_cvxpy_fallback(points: np.ndarray):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import cvxpy as cp

        n, d = points.shape
        X = cp.Variable((d, d), symmetric=True)
        Y = cp.Variable((d,))
        constraints = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
        prob = cp.Problem(cp.Minimize(-cp.log_det(X)), constraints)
        prob.solve(solver=cp.CLARABEL, verbose=False)
        if prob.status not in ("optimal", "optimal_inaccurate"):
            return None
        return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "points" not in problem:
            return False
        if "objective_value" not in solution or "ellipsoid" not in solution:
            return False
        ell = solution["ellipsoid"]
        if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
            return False

        points = np.asarray(problem["points"], dtype=np.float64)
        if points.ndim != 2 or points.shape[0] == 0 or points.shape[1] == 0 or not np.all(np.isfinite(points)):
            return False
        n, d = points.shape

        obj_raw = solution["objective_value"]
        if isinstance(obj_raw, (bool, np.bool_)) or not isinstance(obj_raw, (int, float, np.integer, np.floating)):
            return False
        reported_obj = float(obj_raw)
        if not math.isfinite(reported_obj):
            return False

        X = _parse_real_2d(ell["X"], d, d)
        Y = _parse_real_1d(ell["Y"], d)
        if X is None or Y is None:
            return False

        # 1. X must be symmetric positive definite
        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
            return False
        X_sym = 0.5 * (X + X.T)
        eigvals = np.linalg.eigvalsh(X_sym)
        if float(eigvals[0]) <= 0.0:
            return False
        sign, logdet = np.linalg.slogdet(X_sym)
        if sign <= 0.0 or not math.isfinite(logdet):
            return False

        # 2. Containment constraint: ||X @ a_i + Y||_2 <= 1 for all i
        transformed = points @ X.T + Y[None, :]
        norms = np.linalg.norm(transformed, axis=1)
        r_max = float(np.max(norms))
        if r_max > 1.0 + 1e-4:
            return False

        # 3. Reported objective must match -log det X
        actual_obj = float(-logdet)
        if not math.isclose(reported_obj, actual_obj, rel_tol=1e-4, abs_tol=1e-4):
            return False

        # 4. Compute reference optimal objective
        ref_obj = _mvee_wolfe_atwood(points)
        if ref_obj is None:
            ref_obj = _mvee_cvxpy_fallback(points)
        if ref_obj is None or not math.isfinite(ref_obj):
            return False

        # Check both raw objective and strictly-feasible rescaled objective against optimum
        scaled_feasible_obj = actual_obj + d * math.log(max(1.0, r_max))
        opt_tol = 1e-3 * max(1.0, abs(ref_obj)) + 1e-4
        if actual_obj > ref_obj + opt_tol:
            return False
        if scaled_feasible_obj > ref_obj + opt_tol:
            return False

        return True
    except Exception:
        return False
