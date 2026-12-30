import math
import numpy as np


def _parse_real_2d(obj, nrows: int, ncols: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2 or obj.shape != (nrows, ncols):
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.number) or np.issubdtype(obj.dtype, np.complexfloating):
            return None
        arr = obj.astype(np.float64, copy=False)
    elif isinstance(obj, (list, tuple)):
        if len(obj) != nrows:
            return None
        if nrows == 0:
            return np.empty((0, ncols), dtype=np.float64)
        arr_raw = np.asarray(obj)
        if arr_raw.ndim != 2 or arr_raw.shape != (nrows, ncols):
            return None
        if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number) or np.issubdtype(arr_raw.dtype, np.complexfloating):
            return None
        arr = arr_raw.astype(np.float64, copy=False)
    else:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        if "X" not in problem or "n_components" not in problem:
            return False

        X = np.asarray(problem["X"], dtype=np.float64)
        if X.ndim != 2 or not np.all(np.isfinite(X)):
            return False
        m, n = X.shape

        k_raw = problem["n_components"]
        if isinstance(k_raw, (bool, np.bool_)) or not isinstance(k_raw, (int, np.integer)):
            return False
        k = int(k_raw)
        if k < 0 or k > n:
            return False

        V = _parse_real_2d(solution, k, n)
        if V is None:
            return False
        if k == 0:
            return True

        # 1. Rows of V must be orthonormal: V @ V.T == I_k
        gram = V @ V.T
        orth_err = gram - np.eye(k, dtype=np.float64)
        if float(np.max(np.abs(orth_err))) > 1e-6:
            return False
        if float(np.linalg.norm(orth_err, ord="fro")) > 1e-6 * max(1.0, math.sqrt(k)):
            return False

        if m == 0:
            return True

        # 2. Maximize ||(X - mean(X)) V^T||_F^2
        X_centered = X - np.mean(X, axis=0, keepdims=True)
        s = np.linalg.svd(X_centered, compute_uv=False)
        opt_var = float(np.sum(s[: min(k, s.shape[0])] ** 2))

        proj = X_centered @ V.T
        cand_var = float(np.sum(proj * proj))

        # Also evaluate with exact QR-orthonormalized basis to prevent row-norm inflation gaming
        Q, _ = np.linalg.qr(V.T, mode="reduced")
        proj_orth = X_centered @ Q
        orth_var = float(np.sum(proj_orth * proj_orth))

        tol = 1e-5 * opt_var + 1e-9
        if cand_var < opt_var - tol or cand_var > opt_var + tol:
            return False
        if orth_var < opt_var - tol:
            return False

        return True
    except Exception:
        return False
