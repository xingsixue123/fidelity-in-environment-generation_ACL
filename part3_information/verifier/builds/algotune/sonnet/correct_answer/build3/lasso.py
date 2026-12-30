"""Validator for lasso: w (length d) must (near-)minimise (1/2n)||y - Xw||^2 + 0.1 ||w||_1 (no intercept).

The optimum is computed with sklearn's coordinate descent at a very tight tolerance.  w is accepted when its objective
is within 1e-6 (relative) of that optimum, or when its own duality gap certifies the same accuracy.
"""
import warnings
import numpy as np


def _real_vec(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US':
            return None
        if a.dtype.kind == 'O':
            a = np.array(x, dtype=np.float64)
        if a.dtype.kind == 'c':
            if np.any(a.imag != 0):
                return None
            a = a.real
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        from sklearn import linear_model
        alpha = 0.1
        X = np.asarray(problem['X'], dtype=np.float64)
        y = np.asarray(problem['y'], dtype=np.float64).ravel()
        if X.ndim != 2 or y.shape[0] != X.shape[0]:
            return False
        n, d = X.shape
        w = _real_vec(solution)
        if w is None or w.shape != (d,):
            return False

        def primal(v):
            r = y - X @ v
            return float(r @ r) / (2 * n) + alpha * float(np.abs(v).sum())

        def dual_gap(v):
            r = y - X @ v
            u = r / (n * alpha)
            mx = float(np.max(np.abs(X.T @ u))) if d > 0 else 0.0
            u = u / max(1.0, mx)
            D = (float(y @ y) - float(np.sum((y - n * alpha * u) ** 2))) / (2 * n)
            return primal(v) - D

        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            w_ref = linear_model.Lasso(alpha=alpha, fit_intercept=False, tol=1e-14, max_iter=200000).fit(X, y).coef_
        f_ref = primal(w_ref)
        f = primal(w)
        tol = 1e-6 * max(f_ref, 1e-6)
        if f <= f_ref + tol:
            return True
        return bool(dual_gap(w) <= tol)
    except Exception:
        return False
