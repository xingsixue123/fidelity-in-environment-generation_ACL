import numbers

import numpy as np

_FEAS_TOL = 1e-6      # allowed violation of |X a_i + Y| <= 1
_OBJ_RTOL = 1e-5      # allowed (relative to max(1,|f*|)) gap to the optimal objective
_SYM_RTOL = 1e-6

_CACHE = {}


def _reference_objective(points):
    """Optimal value of  min -logdet X  s.t. |X a_i + Y| <= 1  (cvxpy + Clarabel, as the reference)."""
    key = (points.shape, points.tobytes())
    if key in _CACHE:
        return _CACHE[key]
    n, d = points.shape
    val = None
    try:
        import cvxpy as cp
        X = cp.Variable((d, d), symmetric=True)
        Y = cp.Variable((d,))
        cons = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
        prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
        prob.solve(solver=cp.CLARABEL, verbose=False)
        if prob.status in ("optimal", "optimal_inaccurate") and X.value is not None:
            val = _corrected_objective(points, X.value, Y.value)
            if val is not None and not (val[1] <= 1.0 + 1e-5):
                val = None
            if val is not None:
                val = val[0]
    except Exception:
        val = None
    if val is None:
        val = _khachiyan_objective(points)
    _CACHE[key] = val
    if len(_CACHE) > 64:
        _CACHE.pop(next(iter(_CACHE)))
    return val


def _khachiyan_objective(points, max_iter=200000, tol=1e-11):
    """Fallback: objective of the Khachiyan (Frank-Wolfe) minimum volume enclosing ellipsoid."""
    try:
        P = points
        n, d = P.shape
        Q = np.vstack([P.T, np.ones((1, n))])
        m = d + 1
        u = np.ones(n) / n
        for _ in range(max_iter):
            Xk = (Q * u) @ Q.T
            M = np.einsum("ij,ij->j", Q, np.linalg.solve(Xk, Q))
            j = int(np.argmax(M))
            if M[j] <= m * (1 + tol):
                break
            step = (M[j] - m) / (m * (M[j] - 1.0))
            u = (1 - step) * u
            u[j] += step
        c = P.T @ u
        S = (P - c).T @ ((P - c) * u[:, None])
        A = np.linalg.inv(S) / d          # (x-c)^T A (x-c) <= 1
        w, V = np.linalg.eigh((A + A.T) / 2)
        Xm = (V * np.sqrt(w)) @ V.T
        Ym = -Xm @ c
        res = _corrected_objective(points, Xm, Ym)
        return None if res is None else res[0]
    except Exception:
        return None


def _corrected_objective(points, X, Y):
    """Return (objective after scaling to exact feasibility, max constraint norm) or None."""
    X = np.asarray(X, dtype=float)
    Y = np.asarray(Y, dtype=float)
    d = X.shape[0]
    s = float(np.max(np.linalg.norm(points @ X.T + Y, axis=1)))
    sign, logdet = np.linalg.slogdet((X + X.T) / 2)
    if sign <= 0 or not np.isfinite(logdet) or not np.isfinite(s):
        return None
    obj = -float(logdet)
    if s > 1.0:
        obj += d * float(np.log(s))   # scale (X, Y) -> (X, Y)/s: feasible, objective increases by d*log(s)
    return obj, s


def _as_float_array(x, shape):
    if isinstance(x, (str, bytes, dict, set)) or x is None:
        return None
    arr = np.array(x)
    if arr.dtype.kind not in "iuf" or arr.shape != shape:
        return None
    arr = arr.astype(float)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        points = np.array(problem["points"], dtype=float)
        if points.ndim != 2 or points.shape[0] < 1 or not np.all(np.isfinite(points)):
            return False
        n, d = points.shape

        if not isinstance(solution, dict):
            return False
        obj = solution.get("objective_value")
        ell = solution.get("ellipsoid")
        if isinstance(obj, (bool, np.bool_)) or not isinstance(obj, (numbers.Real, np.integer, np.floating)):
            return False
        if isinstance(obj, np.ndarray):
            return False
        obj = float(obj)
        if not np.isfinite(obj):
            return False
        if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
            return False
        X = _as_float_array(ell["X"], (d, d))
        Y = _as_float_array(ell["Y"], (d,))
        if X is None or Y is None:
            return False

        # X must be symmetric positive definite
        scale = max(1.0, float(np.max(np.abs(X))))
        if np.max(np.abs(X - X.T)) > _SYM_RTOL * scale:
            return False
        Xs = (X + X.T) / 2
        try:
            evals = np.linalg.eigvalsh(Xs)
        except np.linalg.LinAlgError:
            return False
        if not np.all(np.isfinite(evals)) or evals.min() <= 0:
            return False

        # all points inside the ellipsoid |X a_i + Y| <= 1 (full check, every point)
        res = _corrected_objective(points, X, Y)
        if res is None:
            return False
        corrected, s = res
        if not (s <= 1.0 + _FEAS_TOL):
            return False

        # (near-)optimal volume
        fstar = _reference_objective(points)
        if fstar is None or not np.isfinite(fstar):
            return False
        tol = _OBJ_RTOL * max(1.0, abs(fstar))
        if corrected > fstar + tol:
            return False

        # the reported objective value must match the objective of the reported ellipsoid (and hence the optimum)
        if abs(obj - corrected) > tol + d * 1.1e-6:
            return False
        return True
    except Exception:
        return False
