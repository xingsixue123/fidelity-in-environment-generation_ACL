import warnings
import numpy as np
from sklearn import linear_model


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


def _lasso_objective(X: np.ndarray, y: np.ndarray, w: np.ndarray, alpha: float) -> float:
    m = X.shape[0]
    r = y - X @ w
    return float(0.5 / m * np.dot(r, r) + alpha * np.sum(np.abs(w)))


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        if "X" not in problem or "y" not in problem:
            return False

        X = np.asarray(problem["X"], dtype=np.float64)
        y = np.asarray(problem["y"], dtype=np.float64)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)):
            return False

        m, d = X.shape
        alpha = float(problem.get("alpha", 0.1))
        if not np.isfinite(alpha) or alpha < 0.0:
            return False

        w = _parse_real_1d(solution, d)
        if w is None:
            return False
        if d == 0 or m == 0:
            return True

        f_sol = _lasso_objective(X, y, w, alpha)

        # Fast O(m*d) certified duality gap check: dual(theta) <= f* <= f_sol
        if alpha > 0.0:
            r = y - X @ w
            xt_r = X.T @ r
            max_corr = float(np.max(np.abs(xt_r)))
            scale = max(1.0, max_corr / (m * alpha))
            theta = r / scale
            dual_val = float((np.dot(y, theta) - 0.5 * np.dot(theta, theta)) / m)
            gap = f_sol - dual_val
            if gap <= 1e-5 * abs(f_sol) + 1e-7:
                return True

        # Fallback: compute accurate reference optimum with sklearn Lasso
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            clf = linear_model.Lasso(alpha=alpha, fit_intercept=False, tol=1e-5, max_iter=10000)
            clf.fit(X, y)
            w_ref = np.asarray(clf.coef_, dtype=np.float64)

        f_ref = _lasso_objective(X, y, w_ref, alpha)
        if f_sol <= f_ref + 1e-5 * abs(f_ref) + 1e-7:
            return True

        return False
    except Exception:
        return False
