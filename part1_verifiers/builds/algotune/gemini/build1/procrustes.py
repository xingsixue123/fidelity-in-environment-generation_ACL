"""Validator for the procrustes task."""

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
    """Validate orthogonal Procrustes solution G minimizing ||G @ A - B||_F^2 s.t. G^T G = I."""
    try:
        if not isinstance(problem, dict) or "A" not in problem or "B" not in problem:
            return False
        A = np.asarray(problem["A"], dtype=np.float64)
        B = np.asarray(problem["B"], dtype=np.float64)
        if A.ndim != 2 or B.ndim != 2 or A.shape != B.shape:
            return False
        if not (np.all(np.isfinite(A)) and np.all(np.isfinite(B))):
            return False
        n = A.shape[0]

        if not isinstance(solution, dict) or "solution" not in solution:
            return False

        G = _to_real_matrix(solution["solution"], (n, n))
        if G is None:
            return False

        if n == 0:
            return True

        # 1. Orthogonality: G^T G = I_n.
        orth_err = G.T @ G - np.eye(n, dtype=np.float64)
        tol_orth = 1e-5
        if float(np.max(np.abs(orth_err))) > tol_orth:
            return False
        if float(np.linalg.norm(orth_err, "fro")) > tol_orth * np.sqrt(n):
            return False

        # 2. Necessary & sufficient polar-factor optimality for max_{G orth} tr(G^T M), M = B @ A^T:
        #    H = G^T @ M must be symmetric positive semidefinite.
        M = B @ A.T
        fro_M = float(np.linalg.norm(M, "fro"))
        H = G.T @ M
        tol_opt = 1e-5 * fro_M + 1e-12

        if float(np.linalg.norm(H - H.T, "fro")) > tol_opt:
            return False

        H_sym = 0.5 * (H + H.T)
        min_eig = float(np.min(np.linalg.eigvalsh(H_sym)))
        if min_eig < -tol_opt:
            return False

        return True
    except Exception:
        return False
