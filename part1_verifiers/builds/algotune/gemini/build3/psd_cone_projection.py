"""Validator for psd_cone_projection."""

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
        if "A" not in problem or "X" not in solution:
            return False

        A = np.asarray(problem["A"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        X = _parse_real_2d(solution["X"], (n, n))
        if X is None:
            return False
        if n == 0:
            return True

        # 1. Exact unique projection via symmetric eigendecomposition of A
        A_sym = 0.5 * (A + A.T)
        norm_A = float(np.linalg.norm(A_sym, ord="fro"))
        max_A = float(np.max(np.abs(A_sym)))

        # 2. X must be symmetric (tolerance bounded by A, not self-inflatable X)
        if float(np.max(np.abs(X - X.T))) > 1e-5 * max_A + 1e-12:
            return False

        eigvals_A, eigvecs_A = np.linalg.eigh(A_sym)
        pos_eigs = np.maximum(eigvals_A, 0.0)
        X_ref = (eigvecs_A * pos_eigs[None, :]) @ eigvecs_A.T

        # 3. X must be positive semidefinite
        spec_A = float(np.max(np.abs(eigvals_A)))
        X_sym = 0.5 * (X + X.T)
        min_eig_X = float(np.linalg.eigvalsh(X_sym)[0])
        if min_eig_X < -1e-6 * spec_A - 1e-12:
            return False

        # 4. X must match the unique PSD projection X_ref
        diff = X - X_ref
        if float(np.linalg.norm(diff, ord="fro")) > 1e-5 * norm_A + 1e-12:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-12:
            return False

        return True
    except Exception:
        return False
