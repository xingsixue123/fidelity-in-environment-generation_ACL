"""Validator for the lasso task."""

from __future__ import annotations

import numpy as np
from sklearn import linear_model


def _to_real_1d(obj, length: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != length:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_) or np.iscomplexobj(obj):
            return None
        if np.issubdtype(obj.dtype, np.floating) or np.issubdtype(obj.dtype, np.integer):
            arr = obj.astype(np.float64, copy=False)
            return arr if np.all(np.isfinite(arr)) else None
        if obj.dtype == object:
            vals = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)) or not isinstance(
                    v, (int, float, np.integer, np.floating)
                ):
                    return None
                fv = float(v)
                if not np.isfinite(fv):
                    return None
                vals.append(fv)
            return np.array(vals, dtype=np.float64)
        return None

    if len(obj) != length:
        return None
    vals = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(
            v, (int, float, np.integer, np.floating)
        ):
            return None
        fv = float(v)
        if not np.isfinite(fv):
            return None
        vals.append(fv)
    return np.array(vals, dtype=np.float64)


def _lasso_objective(X: np.ndarray, y: np.ndarray, w: np.ndarray, alpha: float) -> float:
    m = y.shape[0]
    r = y - X @ w
    return float(0.5 / m * float(np.dot(r, r)) + alpha * float(np.sum(np.abs(w))))


def is_solution(problem, solution) -> bool:
    """Validate Lasso regression coefficients minimizing (1/(2m))||y - Xw||^2 + 0.1||w||_1."""
    try:
        if not isinstance(problem, dict) or "X" not in problem or "y" not in problem:
            return False
        X = np.asarray(problem["X"], dtype=np.float64)
        y = np.asarray(problem["y"], dtype=np.float64)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(y))):
            return False
        m, d = X.shape
        if m == 0:
            return False

        w = _to_real_1d(solution, d)
        if w is None:
            return False
        if d == 0:
            return True

        alpha = float(problem.get("alpha", 0.1))
        if not np.isfinite(alpha) or alpha < 0.0:
            return False

        # Fast path: Fenchel duality gap certificate in O(m * d).
        r = y - X @ w
        primal = float(0.5 / m * float(np.dot(r, r)) + alpha * float(np.sum(np.abs(w))))
        if alpha > 0.0:
            u_raw = r / m
            dual_norm = float(np.max(np.abs(X.T @ u_raw)))
            scale = max(1.0, dual_norm / alpha)
            u_feas = u_raw / scale
            dual = float(np.dot(u_feas, y) - 0.5 * m * float(np.dot(u_feas, u_feas)))
            gap = primal - dual
            tol_fast = 5e-4 * abs(primal) + 1e-10
            if gap <= tol_fast:
                return True

        # Fallback: compute accurate optimal objective via coordinate descent (tol=1e-7).
        if alpha == 0.0:
            w_opt, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        else:
            clf = linear_model.Lasso(
                alpha=alpha,
                fit_intercept=False,
                tol=1e-7,
                max_iter=50000,
                selection="cyclic",
            )
            clf.fit(X, y)
            w_opt = np.asarray(clf.coef_, dtype=np.float64)

        opt_obj = _lasso_objective(X, y, w_opt, alpha)
        tol_obj = 1e-4 * abs(opt_obj) + 1e-10
        return bool(primal <= opt_obj + tol_obj)
    except Exception:
        return False
