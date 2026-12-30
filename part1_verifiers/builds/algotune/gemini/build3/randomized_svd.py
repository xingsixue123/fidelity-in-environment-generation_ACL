"""Validator for randomized_svd."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.utils.extmath import randomized_svd


def _parse_real_array(obj: Any, expected_shape: tuple[int, ...]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.shape != expected_shape:
        return None
    if arr.size == 0:
        return arr.astype(np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    if isinstance(obj, (list, tuple)):
        if len(expected_shape) == 1:
            if any(isinstance(v, (bool, np.bool_)) for v in obj):
                return None
        elif len(expected_shape) == 2:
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
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "matrix" not in problem or "n_components" not in problem:
            return False
        for key in ("U", "S", "V"):
            if key not in solution:
                return False

        A = np.asarray(problem["matrix"], dtype=np.float64)
        k_raw = problem["n_components"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)

        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        if k < 0 or k > min(n, m):
            return False

        U = _parse_real_array(solution["U"], (n, k))
        S = _parse_real_array(solution["S"], (k,))
        V = _parse_real_array(solution["V"], (m, k))
        if U is None or S is None or V is None:
            return False

        if k == 0:
            return True

        # 1. Orthonormality of columns of U and V
        eye_k = np.eye(k)
        u_err = U.T @ U - eye_k
        v_err = V.T @ V - eye_k
        if float(np.max(np.abs(u_err))) > 1e-5 or float(np.linalg.norm(u_err, ord="fro")) > 1e-5 * np.sqrt(k):
            return False
        if float(np.max(np.abs(v_err))) > 1e-5 or float(np.linalg.norm(v_err, ord="fro")) > 1e-5 * np.sqrt(k):
            return False

        # 2. Singular values must be non-negative and sorted in descending order
        s_scale = float(np.max(np.abs(S)))
        if np.any(S < -1e-7 * s_scale - 1e-12):
            return False
        if k > 1 and np.any(np.diff(S) > 1e-7 * s_scale + 1e-12):
            return False

        # 3. Consistency between (U, S, V) and A: U^T A V should match diag(S)
        AV = A @ V
        B = U.T @ AV  # (k, k)
        s_norm = float(np.linalg.norm(S))
        if float(np.linalg.norm(B - np.diag(S), ord="fro")) > 1e-2 * s_norm + 1e-12:
            return False

        # 4. Approximation quality compared against deterministic reference randomized SVD
        norm_A = float(np.linalg.norm(A, ord="fro"))
        n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        U_ref, S_ref, Vt_ref = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)

        approx_sol = (U * S[None, :]) @ V.T
        sol_err = float(np.linalg.norm(A - approx_sol, ord="fro"))
        approx_ref = (U_ref * S_ref[None, :]) @ Vt_ref
        ref_err = float(np.linalg.norm(A - approx_ref, ord="fro"))

        if sol_err > 1.05 * ref_err + 1e-5 * norm_A + 1e-12:
            return False

        # Captured energy ||A||_F^2 - ||A - U diag(S) V^T||_F^2 = 2 tr(diag(S) B) - ||S||_2^2
        # Guards against trivial S=0 shortcuts when k << min(n, m) on full-rank matrices
        sol_cap = 2.0 * float(np.sum(S * np.diag(B))) - float(np.sum(S * S))
        ref_cap = float(np.sum(S_ref * S_ref))
        if sol_cap < 0.95 * ref_cap - 1e-5 * (norm_A * norm_A) - 1e-12:
            return False

        return True
    except Exception:
        return False
