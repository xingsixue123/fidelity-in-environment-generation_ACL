"""Validator for lu_factorization."""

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
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "matrix" not in problem or "LU" not in solution:
            return False

        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        lu_dict = solution["LU"]
        if not isinstance(lu_dict, dict):
            return False
        for key in ("P", "L", "U"):
            if key not in lu_dict:
                return False

        P = _parse_real_2d(lu_dict["P"], (n, n))
        L = _parse_real_2d(lu_dict["L"], (n, n))
        U = _parse_real_2d(lu_dict["U"], (n, n))
        if P is None or L is None or U is None:
            return False

        if n == 0:
            return True

        # 1. P must be a permutation matrix (entries in {0, 1}, each row/col sums to 1)
        P_round = np.round(P)
        if np.any((P_round != 0.0) & (P_round != 1.0)):
            return False
        if float(np.max(np.abs(P - P_round))) > 1e-6:
            return False
        if not np.all(np.sum(P_round, axis=0) == 1.0):
            return False
        if not np.all(np.sum(P_round, axis=1) == 1.0):
            return False

        # 2. L must be unit lower triangular (ones on diagonal, zeros above diagonal)
        norm_A = float(np.linalg.norm(A, ord="fro"))
        max_A = float(np.max(np.abs(A)))
        if float(np.max(np.abs(np.diag(L) - 1.0))) > 1e-6:
            return False
        if n > 1 and float(np.max(np.abs(np.triu(L, k=1)))) > 1e-6:
            return False

        # 3. U must be upper triangular (zeros below diagonal; tolerance scaled by A, not self-inflatable U)
        if n > 1 and float(np.max(np.abs(np.tril(U, k=-1)))) > 1e-6 * max_A + 1e-12:
            return False

        # 4. Reconstruction: A = P @ L @ U
        recon = P @ (L @ U)
        diff = A - recon
        if float(np.linalg.norm(diff, ord="fro")) > 1e-5 * norm_A + 1e-12:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-12:
            return False

        return True
    except Exception:
        return False
