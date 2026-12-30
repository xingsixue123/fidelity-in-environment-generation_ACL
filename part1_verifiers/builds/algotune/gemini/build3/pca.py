"""Validator for pca."""

from __future__ import annotations

from typing import Any

import numpy as np


def _parse_real_2d(obj: Any, expected_shape: tuple[int, int]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 2 or arr.shape != expected_shape:
        return None
    if arr.size == 0:
        return arr.astype(np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        for row in obj:
            if not isinstance(row, (list, tuple, np.ndarray)):
                return None
            if isinstance(row, (list, tuple)) and any(isinstance(v, (bool, np.bool_)) for v in row):
                return None
    out = arr.astype(np.float64, copy=False)
    if not np.all(np.isfinite(out)):
        return None
    return out


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        if "X" not in problem or "n_components" not in problem:
            return False

        X = np.asarray(problem["X"], dtype=np.float64)
        k_raw = problem["n_components"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)

        if X.ndim != 2 or not np.all(np.isfinite(X)):
            return False
        m, n = X.shape
        if k < 0 or k > n:
            return False

        V = _parse_real_2d(solution, (k, n))
        if V is None:
            return False

        if k == 0:
            return True

        # 1. Row orthonormality: V @ V.T == I_k
        gram_err = V @ V.T - np.eye(k)
        if float(np.max(np.abs(gram_err))) > 1e-5:
            return False
        if float(np.linalg.norm(gram_err, ord="fro")) > 1e-5 * np.sqrt(k):
            return False

        if m == 0:
            return True

        # 2. Maximizing ||(X - mean(X)) @ V.T||_F^2
        Xc = X - np.mean(X, axis=0, keepdims=True)
        # Orthonormalize V.T via QR so tiny norm inflation within 1e-5 cannot inflate captured variance
        Q, _ = np.linalg.qr(V.T, mode="reduced")
        clean_var = float(np.sum((Xc @ Q) ** 2))

        # Exact optimal captured variance = sum_{i=1}^k sigma_i(Xc)^2
        singular_vals = np.linalg.svd(Xc, compute_uv=False)
        opt_var = float(np.sum(singular_vals[:k] ** 2))

        # Allow small relative tolerance (e.g., randomized SVD in sklearn PCA for large matrices)
        tol = 1e-4 * opt_var + 1e-12
        if clean_var < opt_var - tol:
            return False

        return True
    except Exception:
        return False
