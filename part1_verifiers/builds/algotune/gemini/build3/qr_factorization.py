"""Validator for qr_factorization."""

from __future__ import annotations

from typing import Any

import numpy as np


def _parse_real_2d(obj: Any) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != 2:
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
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "matrix" not in problem or "QR" not in solution:
            return False

        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        m, n_col = A.shape

        qr_dict = solution["QR"]
        if not isinstance(qr_dict, dict) or "Q" not in qr_dict or "R" not in qr_dict:
            return False

        Q = _parse_real_2d(qr_dict["Q"])
        R = _parse_real_2d(qr_dict["R"])
        if Q is None or R is None:
            return False

        # Accept reduced QR (p = min(m, n_col)) or complete QR (p = m)
        valid_p = {min(m, n_col), m}
        if Q.shape[0] != m or R.shape[1] != n_col or Q.shape[1] != R.shape[0]:
            return False
        p = Q.shape[1]
        if p not in valid_p:
            return False

        if m == 0 or n_col == 0 or p == 0:
            return True

        # 1. Q has orthonormal columns: Q^T Q == I_p
        orth_err = Q.T @ Q - np.eye(p)
        if float(np.max(np.abs(orth_err))) > 1e-5:
            return False
        if float(np.linalg.norm(orth_err, ord="fro")) > 1e-5 * np.sqrt(p):
            return False

        # 2. R is upper triangular (entries strictly below main diagonal are 0; scaled by A, not R)
        norm_A = float(np.linalg.norm(A, ord="fro"))
        max_A = float(np.max(np.abs(A)))
        lower = np.tril(R, k=-1)
        if float(np.max(np.abs(lower))) > 1e-6 * max_A + 1e-12:
            return False

        # 3. Reconstruction: Q @ R == A
        diff = Q @ R - A
        if float(np.linalg.norm(diff, ord="fro")) > 1e-5 * norm_A + 1e-12:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-12:
            return False

        return True
    except Exception:
        return False
