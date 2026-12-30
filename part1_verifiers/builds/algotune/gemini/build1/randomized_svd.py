"""Validator for the randomized_svd task."""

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


def _to_real_array(obj, shape: tuple[int, ...]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if 0 in shape:
        if isinstance(obj, np.ndarray) and obj.shape == shape and obj.dtype != np.bool_:
            return obj.astype(np.float64, copy=False)
        if len(shape) == 1 and isinstance(obj, (list, tuple)) and len(obj) == 0:
            return np.empty(shape, dtype=np.float64)
        return None
    if _contains_bool_or_invalid(obj, max_depth=len(shape)):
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
    if not (np.issubdtype(arr.dtype, np.floating) or np.issubdtype(arr.dtype, np.integer)):
        return None
    try:
        arr = arr.astype(np.float64, copy=False)
    except Exception:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    """Validate approximate rank-k SVD: orthonormal U, V; non-negative descending S; tight approximation."""
    try:
        if not isinstance(problem, dict) or "matrix" not in problem or "n_components" not in problem:
            return False
        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        raw_k = problem["n_components"]
        if isinstance(raw_k, (bool, np.bool_)) or not isinstance(raw_k, (int, np.integer)):
            return False
        k = int(raw_k)
        if k < 0 or k > min(n, m):
            return False

        if not isinstance(solution, dict):
            return False
        if not all(key in solution for key in ("U", "S", "V")):
            return False

        U = _to_real_array(solution["U"], (n, k))
        S = _to_real_array(solution["S"], (k,))
        V = _to_real_array(solution["V"], (m, k))
        if U is None or S is None or V is None:
            return False

        if k == 0:
            return True

        # 1. Orthonormality of columns of U and V.
        I_k = np.eye(k, dtype=np.float64)
        tol_orth = 1e-5
        u_err = U.T @ U - I_k
        v_err = V.T @ V - I_k
        if float(np.max(np.abs(u_err))) > tol_orth or float(np.linalg.norm(u_err, "fro")) > tol_orth * np.sqrt(k):
            return False
        if float(np.max(np.abs(v_err))) > tol_orth or float(np.linalg.norm(v_err, "fro")) > tol_orth * np.sqrt(k):
            return False

        # 2. Non-negative, descending singular values.
        s_scale = max(1.0, float(np.max(np.abs(S))))
        if np.any(S < -1e-6 * s_scale):
            return False
        if k > 1 and np.any(np.diff(S) > 1e-5 * s_scale):
            return False

        # 3. Compute exact singular values of A via smaller Gram matrix.
        norm_A_sq = float(np.sum(A * A))
        norm_A = float(np.sqrt(norm_A_sq))
        if norm_A == 0.0:
            return bool(float(np.max(np.abs(S))) <= 1e-6)

        if n >= m:
            gram = A.T @ A
        else:
            gram = A @ A.T
        gram = 0.5 * (gram + gram.T)
        eigs = np.maximum(np.linalg.eigvalsh(gram)[::-1], 0.0)
        sigmas_top = np.sqrt(eigs[:k])
        opt_captured_sq = float(np.sum(eigs[:k]))
        err_opt = float(np.sqrt(max(0.0, norm_A_sq - opt_captured_sq)))

        # 4. Reconstruction accuracy: ||A - U diag(S) V^T||_F close to optimal rank-k error.
        A_hat = (U * S[np.newaxis, :]) @ V.T
        err_cand = float(np.linalg.norm(A - A_hat, "fro"))
        if err_cand > err_opt * 1.05 + 1e-4 * norm_A:
            return False

        # 5. Consistency of S with projected matrix U^T A V and true top-k singular values.
        B = U.T @ (A @ V)
        rayleigh_err = float(np.linalg.norm(B - np.diag(S), "fro"))
        if rayleigh_err > 0.05 * max(1.0, float(np.linalg.norm(S))) + 1e-4 * norm_A:
            return False

        s_diff = float(np.linalg.norm(S - sigmas_top))
        if s_diff > 0.05 * max(1.0, float(np.linalg.norm(sigmas_top))) + 1e-4 * norm_A:
            return False

        return True
    except Exception:
        return False
