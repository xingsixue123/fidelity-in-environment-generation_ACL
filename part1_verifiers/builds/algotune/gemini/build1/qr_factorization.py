"""Validator for the qr_factorization task."""

from __future__ import annotations

import numpy as np


def _has_bool_2d(obj) -> bool:
    if isinstance(obj, np.ndarray):
        return bool(obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_))
    if not isinstance(obj, (list, tuple)):
        return True
    for row in obj:
        if isinstance(row, np.ndarray):
            if row.dtype == np.bool_ or np.issubdtype(row.dtype, np.bool_):
                return True
        elif isinstance(row, (list, tuple)):
            types = set(map(type, row))
            if bool in types or np.bool_ in types:
                return True
        else:
            return True
    return False


def _to_real_2d(obj) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 2:
        return None
    if arr.dtype == object or arr.dtype == np.bool_ or np.issubdtype(arr.dtype, np.bool_):
        return None
    if np.iscomplexobj(arr):
        return None
    if arr.size > 0 and not (
        np.issubdtype(arr.dtype, np.floating) or np.issubdtype(arr.dtype, np.integer)
    ):
        return None
    if not isinstance(obj, np.ndarray) and arr.size > 0 and _has_bool_2d(obj):
        return None
    try:
        arr = arr.astype(np.float64, copy=False)
    except Exception:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    """Validate A = Q @ R with orthonormal columns in Q and upper triangular R."""
    try:
        if not isinstance(problem, dict) or "matrix" not in problem:
            return False
        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        m, p = A.shape

        if not isinstance(solution, dict) or "QR" not in solution:
            return False
        qr_dict = solution["QR"]
        if not isinstance(qr_dict, dict) or "Q" not in qr_dict or "R" not in qr_dict:
            return False

        if m == 0 or p == 0:
            Q = _to_real_2d(qr_dict["Q"])
            R = _to_real_2d(qr_dict["R"])
            if Q is None or R is None:
                return False
            valid_k = {min(m, p), m}
            return bool(Q.shape[0] == m and R.shape[1] == p and Q.shape[1] == R.shape[0] and Q.shape[1] in valid_k)

        Q = _to_real_2d(qr_dict["Q"])
        R = _to_real_2d(qr_dict["R"])
        if Q is None or R is None:
            return False

        # Accept both reduced QR (k = min(m, p)) and full QR (k = m).
        valid_k = {min(m, p), m}
        if Q.shape[0] != m or R.shape[1] != p or Q.shape[1] != R.shape[0]:
            return False
        k = Q.shape[1]
        if k not in valid_k:
            return False

        # 1. Orthonormal columns of Q: Q^T Q = I_k.
        orth_err = Q.T @ Q - np.eye(k, dtype=np.float64)
        tol_orth = 1e-5
        if float(np.max(np.abs(orth_err))) > tol_orth:
            return False
        if float(np.linalg.norm(orth_err, "fro")) > tol_orth * np.sqrt(k):
            return False

        max_A = float(np.max(np.abs(A)))
        fro_A = float(np.linalg.norm(A, "fro"))

        # 2. Upper triangular R (all entries below main diagonal are zero).
        lower_R = np.tril(R, k=-1)
        if lower_R.size > 0:
            if float(np.max(np.abs(lower_R))) > 1e-6 * max(float(np.max(np.abs(R))), max_A) + 1e-12:
                return False
            if float(np.linalg.norm(lower_R, "fro")) > 1e-6 * max(
                float(np.linalg.norm(R, "fro")), fro_A
            ) + 1e-12:
                return False

        # 3. Reconstruction A = Q @ R.
        diff = Q @ R - A
        if float(np.linalg.norm(diff, "fro")) > 1e-5 * fro_A + 1e-12:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-12:
            return False

        return True
    except Exception:
        return False
