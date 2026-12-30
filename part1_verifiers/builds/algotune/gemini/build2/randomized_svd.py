import math
import numpy as np
from sklearn.utils.extmath import randomized_svd as _sk_randomized_svd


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


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "matrix" not in problem or "n_components" not in problem:
            return False
        for key in ("U", "S", "V"):
            if key not in solution:
                return False

        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape

        k_raw = problem["n_components"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)
        if k < 0 or k > min(n, m):
            return False

        U = _parse_real_2d(solution["U"], n, k)
        S = _parse_real_1d(solution["S"], k)
        V = _parse_real_2d(solution["V"], m, k)
        if U is None or S is None or V is None:
            return False
        if k == 0:
            return True

        norm_A = float(np.linalg.norm(A, ord="fro"))

        # 1. Orthonormality of U and V columns
        I_k = np.eye(k, dtype=np.float64)
        u_err = U.T @ U - I_k
        v_err = V.T @ V - I_k
        orth_frob_tol = 1e-5 * max(1.0, math.sqrt(k))
        if float(np.max(np.abs(u_err))) > 1e-5 or float(np.linalg.norm(u_err, ord="fro")) > orth_frob_tol:
            return False
        if float(np.max(np.abs(v_err))) > 1e-5 or float(np.linalg.norm(v_err, ord="fro")) > orth_frob_tol:
            return False

        # 2. Singular values S must be non-negative and sorted descending
        if float(np.min(S)) < -1e-7 * max(1.0, norm_A):
            return False
        if k > 1:
            if np.any(S[:-1] < S[1:] - 1e-6 * max(1.0, float(S[0]))):
                return False

        # 3. Ritz consistency: U^T A V == diag(S) (catches corrupted/scaled S even on noisy/random matrices)
        projected = U.T @ (A @ V)
        ritz_err = projected - np.diag(S)
        if float(np.linalg.norm(ritz_err, ord="fro")) > 1e-4 * norm_A + 1e-9:
            return False

        # 4. Reconstruction approximation error compared to deterministic reference randomized_svd
        A_hat = (U * S[None, :]) @ V.T
        err_cand = float(np.linalg.norm(A - A_hat, ord="fro"))

        matrix_type = problem.get("matrix_type", "low_rank")
        n_iter = 10 if matrix_type == "ill_conditioned" else 5
        U_ref, s_ref, Vt_ref = _sk_randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
        A_ref = (U_ref * s_ref[None, :]) @ Vt_ref
        err_ref = float(np.linalg.norm(A - A_ref, ord="fro"))

        if err_cand > 1.05 * err_ref + 1e-5 * norm_A + 1e-10:
            return False

        return True
    except Exception:
        return False
