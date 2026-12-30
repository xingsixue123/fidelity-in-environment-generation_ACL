"""Validator for lasso."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
from sklearn import linear_model

_ALPHA = 0.1


def _parse_real_1d(obj: Any, expected_len: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 1 or arr.shape[0] != expected_len:
        return None
    if expected_len == 0:
        return np.empty(0, dtype=np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        if any(isinstance(v, (bool, np.bool_)) for v in obj):
            return None
    out = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(out)):
        return None
    return out


def _lasso_objective(X: np.ndarray, y: np.ndarray, w: np.ndarray, alpha: float) -> float:
    n = y.shape[0]
    r = y - X @ w
    return float(0.5 / n * np.dot(r, r) + alpha * np.sum(np.abs(w)))


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        if "X" not in problem or "y" not in problem:
            return False

        X = np.asarray(problem["X"], dtype=np.float64)
        y = np.asarray(problem["y"], dtype=np.float64)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(y))):
            return False

        n, d = X.shape
        w = _parse_real_1d(solution, d)
        if w is None:
            return False

        if d == 0:
            return True
        if n == 0:
            # With no samples, minimizing alpha * ||w||_1 gives w = 0
            return bool(np.allclose(w, 0.0, atol=1e-6))

        alpha = _ALPHA
        r = y - X @ w
        sol_obj = float(0.5 / n * np.dot(r, r) + alpha * np.sum(np.abs(w)))

        # Fast mathematical optimality certificate via Fenchel dual lower bound:
        # For any u with ||X^T u / n||_inf <= alpha,
        # D(u) = -(1/(2n)) ||u||^2 + (1/n) u^T y <= P(w*) <= P(w).
        g = (X.T @ r) / n
        max_g = float(np.max(np.abs(g))) if d > 0 else 0.0
        scale = max(1.0, max_g / alpha)
        u = r / scale
        dual_obj = float(-0.5 / n * np.dot(u, u) + np.dot(u, y) / n)
        if sol_obj - dual_obj <= 1e-4 * max(1.0, abs(sol_obj)):
            return True

        # Fallback: compare objective against tight deterministic coordinate-descent reference
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            clf = linear_model.Lasso(alpha=alpha, fit_intercept=False, tol=1e-8, max_iter=20000)
            clf.fit(X, y)
            w_ref = np.asarray(clf.coef_, dtype=np.float64)
        ref_obj = _lasso_objective(X, y, w_ref, alpha)

        return bool(sol_obj <= ref_obj + 1e-4 * max(1.0, abs(ref_obj)))
    except Exception:
        return False
