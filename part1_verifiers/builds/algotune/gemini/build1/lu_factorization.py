"""Validator for the lu_factorization task."""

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


def _to_real_matrix(obj, shape: tuple[int, int]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if shape == (0, 0):
        if isinstance(obj, (list, tuple)) and len(obj) == 0:
            return np.empty((0, 0), dtype=np.float64)
        if isinstance(obj, np.ndarray) and obj.shape == (0, 0) and obj.dtype != np.bool_:
            return obj.astype(np.float64, copy=False)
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
    if not isinstance(obj, np.ndarray) and _has_bool_2d(obj):
        return None
    try:
        arr = arr.astype(np.float64, copy=False)
    except Exception:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    """Validate A = P @ L @ U with permutation P, unit lower triangular L, upper triangular U."""
    try:
        if not isinstance(problem, dict) or "matrix" not in problem:
            return False
        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        if not isinstance(solution, dict) or "LU" not in solution:
            return False
        lu_dict = solution["LU"]
        if not isinstance(lu_dict, dict):
            return False
        if not all(k in lu_dict for k in ("P", "L", "U")):
            return False

        P = _to_real_matrix(lu_dict["P"], (n, n))
        L = _to_real_matrix(lu_dict["L"], (n, n))
        U = _to_real_matrix(lu_dict["U"], (n, n))
        if P is None or L is None or U is None:
            return False

        if n == 0:
            return True

        # 1. P must be a permutation matrix (entries in {0, 1}, exactly one 1 per row & col).
        P_round = np.round(P)
        if float(np.max(np.abs(P - P_round))) > 1e-6:
            return False
        if not np.all((P_round == 0.0) | (P_round == 1.0)):
            return False
        if not np.all(np.sum(P_round, axis=0) == 1.0):
            return False
        if not np.all(np.sum(P_round, axis=1) == 1.0):
            return False

        max_A = float(np.max(np.abs(A)))
        fro_A = float(np.linalg.norm(A, "fro"))

        # 2. L must be lower triangular with ones on the diagonal.
        upper_L = np.triu(L, k=1)
        if float(np.max(np.abs(upper_L))) > 1e-6 * max(1.0, float(np.max(np.abs(L)))):
            return False
        if float(np.linalg.norm(upper_L, "fro")) > 1e-6 * max(1.0, float(np.linalg.norm(L, "fro"))):
            return False
        if float(np.max(np.abs(np.diag(L) - 1.0))) > 1e-6:
            return False

        # 3. U must be upper triangular.
        lower_U = np.tril(U, k=-1)
        if float(np.max(np.abs(lower_U))) > 1e-6 * max(float(np.max(np.abs(U))), max_A) + 1e-12:
            return False
        if float(np.linalg.norm(lower_U, "fro")) > 1e-6 * max(
            float(np.linalg.norm(U, "fro")), fro_A
        ) + 1e-12:
            return False

        # 4. Reconstruction A = P @ L @ U.
        recon = P @ L @ U
        diff = recon - A
        if float(np.linalg.norm(diff, "fro")) > 1e-5 * fro_A + 1e-12:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-12:
            return False

        return True
    except Exception:
        return False
