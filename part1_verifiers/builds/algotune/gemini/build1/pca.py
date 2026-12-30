"""Validator for the pca task."""

from __future__ import annotations

import numpy as np


def _contains_bool_or_invalid(obj, max_depth: int = 2) -> bool:
    if isinstance(obj, np.ndarray):
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return True
        if obj.dtype == object:
            return any(
                isinstance(x, (bool, np.bool_, str, bytes, dict, set)) or x is None
                for x in obj.flat
            )
        return False
    if isinstance(obj, (list, tuple)):
        if max_depth <= 0:
            return True
        for item in obj:
            if isinstance(item, (list, tuple, np.ndarray)):
                if _contains_bool_or_invalid(item, max_depth - 1):
                    return True
            elif isinstance(item, (bool, np.bool_)) or not isinstance(
                item, (int, float, np.integer, np.floating)
            ):
                return True
        return False
    return True


def _to_real_matrix(obj, shape: tuple[int, int]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if shape[0] == 0:
        if isinstance(obj, (list, tuple)) and len(obj) == 0:
            return np.empty(shape, dtype=np.float64)
        if isinstance(obj, np.ndarray) and obj.shape == shape and obj.dtype != np.bool_:
            return obj.astype(np.float64, copy=False)
        return None
    if _contains_bool_or_invalid(obj, max_depth=2):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.shape != shape:
        return None
    if arr.dtype == object or arr.dtype == np.bool_ or np.issubdtype(arr.dtype, np.bool_):
        return None
    if np.iscomplexobj(arr):
        return None
    if arr.size > 0 and not (
        np.issubdtype(arr.dtype, np.floating) or np.issubdtype(arr.dtype, np.integer)
    ):
        return None
    try:
        arr = arr.astype(np.float64, copy=False)
    except Exception:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    """Validate PCA basis V of shape (n_components, n) with orthonormal rows maximizing captured variance."""
    try:
        if not isinstance(problem, dict) or "X" not in problem or "n_components" not in problem:
            return False
        X = np.asarray(problem["X"], dtype=np.float64)
        if X.ndim != 2 or not np.all(np.isfinite(X)):
            return False
        m, n = X.shape
        raw_k = problem["n_components"]
        if isinstance(raw_k, (bool, np.bool_)) or not isinstance(raw_k, (int, np.integer)):
            return False
        k = int(raw_k)
        if k < 0 or k > n or m == 0:
            return False

        V = _to_real_matrix(solution, (k, n))
        if V is None:
            return False

        if k == 0:
            return True

        # 1. Orthonormal rows: V @ V^T == I_k.
        gram_err = V @ V.T - np.eye(k, dtype=np.float64)
        tol_orth = 1e-5
        if float(np.max(np.abs(gram_err))) > tol_orth:
            return False
        if float(np.linalg.norm(gram_err, "fro")) > tol_orth * np.sqrt(k):
            return False

        # 2. Center X and evaluate captured variance using exact orthonormalized subspace Q
        #    so slight norm inflation within tol_orth cannot game the variance objective.
        X_c = X - np.mean(X, axis=0, keepdims=True)
        Q, _ = np.linalg.qr(V.T, mode="reduced")
        proj = X_c @ Q
        cand_var = float(np.sum(proj * proj))

        # 3. Compute optimal variance = sum of top-k eigenvalues of X_c^T X_c.
        if m >= n:
            gram = X_c.T @ X_c
        else:
            gram = X_c @ X_c.T
        gram = 0.5 * (gram + gram.T)
        eigs = np.linalg.eigvalsh(gram)
        eigs = np.maximum(eigs, 0.0)
        k_eff = min(k, eigs.size)
        opt_var = float(np.sum(eigs[-k_eff:])) if k_eff > 0 else 0.0
        total_var = float(np.sum(eigs))

        tol_var = 1e-5 * opt_var + 1e-8 * total_var + 1e-12
        if cand_var + tol_var < opt_var:
            return False

        return True
    except Exception:
        return False
