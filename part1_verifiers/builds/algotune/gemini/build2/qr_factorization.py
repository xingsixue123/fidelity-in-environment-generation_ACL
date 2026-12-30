import math
import numpy as np


def _parse_real_2d_any_shape(obj):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.number) or np.issubdtype(obj.dtype, np.complexfloating):
            return None
        arr = obj.astype(np.float64, copy=False)
    elif isinstance(obj, (list, tuple)):
        if len(obj) == 0:
            return np.empty((0, 0), dtype=np.float64)
        arr_raw = np.asarray(obj)
        if arr_raw.ndim != 2:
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
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "matrix" not in problem or "QR" not in solution:
            return False
        qr_dict = solution["QR"]
        if not isinstance(qr_dict, dict) or "Q" not in qr_dict or "R" not in qr_dict:
            return False

        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        m, p = A.shape

        Q = _parse_real_2d_any_shape(qr_dict["Q"])
        R = _parse_real_2d_any_shape(qr_dict["R"])
        if Q is None or R is None:
            return False

        if m == 0 or p == 0:
            return bool(Q.shape[0] == m and R.shape[1] == p and Q.shape[1] == R.shape[0])

        # Accept reduced QR (k_q == min(m, p)) or full QR (k_q == m)
        valid_kq = {min(m, p), m}
        if Q.shape[0] != m or R.shape[1] != p or Q.shape[1] != R.shape[0]:
            return False
        k_q = Q.shape[1]
        if k_q not in valid_kq:
            return False

        # 1. Q has orthonormal columns: Q^T Q == I_{k_q}
        orth_err = Q.T @ Q - np.eye(k_q, dtype=np.float64)
        if float(np.max(np.abs(orth_err))) > 1e-6:
            return False
        if float(np.linalg.norm(orth_err, ord="fro")) > 1e-6 * max(1.0, math.sqrt(k_q)):
            return False

        # 2. R is upper triangular (strictly lower triangle == 0)
        R_lower = np.tril(R, k=-1)
        norm_R = float(np.linalg.norm(R, ord="fro"))
        max_R = float(np.max(np.abs(R)))
        if float(np.linalg.norm(R_lower, ord="fro")) > 1e-6 * norm_R + 1e-10:
            return False
        if float(np.max(np.abs(R_lower))) > 1e-6 * max_R + 1e-10:
            return False

        # 3. Reconstruction: Q @ R == A
        residual = Q @ R - A
        norm_A = float(np.linalg.norm(A, ord="fro"))
        max_A = float(np.max(np.abs(A)))
        if float(np.linalg.norm(residual, ord="fro")) > 1e-6 * norm_A + 1e-10:
            return False
        if float(np.max(np.abs(residual))) > 1e-6 * max_A + 1e-10:
            return False

        return True
    except Exception:
        return False
