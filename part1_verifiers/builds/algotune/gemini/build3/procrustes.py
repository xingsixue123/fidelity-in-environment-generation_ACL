"""Validator for procrustes."""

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
        if "A" not in problem or "B" not in problem or "solution" not in solution:
            return False

        A = np.asarray(problem["A"], dtype=np.float64)
        B = np.asarray(problem["B"], dtype=np.float64)
        if A.ndim != 2 or B.ndim != 2 or A.shape != B.shape:
            return False
        if not (np.all(np.isfinite(A)) and np.all(np.isfinite(B))):
            return False
        n = A.shape[0]

        G = _parse_real_2d(solution["solution"], (n, n))
        if G is None:
            return False
        if n == 0:
            return True

        # 1. Orthogonality: G^T G == I_n (equivalent to G G^T == I_n for square G)
        orth_err = G.T @ G - np.eye(n)
        if float(np.max(np.abs(orth_err))) > 1e-5:
            return False
        if float(np.linalg.norm(orth_err, ord="fro")) > 1e-5 * np.sqrt(n):
            return False

        # 2. Exact global optimality via polar decomposition theorem:
        # Minimizing ||G A - B||_F^2 over orthogonal G is equivalent to maximizing tr(G^T M)
        # where M = B A^T, which holds iff S = G^T M is symmetric positive semidefinite.
        # This holds even when M is singular (non-unique optimal G).
        M = B @ A.T
        norm_M = float(np.linalg.norm(M, ord="fro"))
        if norm_M <= 1e-15:
            return True
        max_M = float(np.max(np.abs(M)))
        S = G.T @ M

        asym = S - S.T
        if float(np.linalg.norm(asym, ord="fro")) > 1e-5 * norm_M + 1e-12:
            return False
        if float(np.max(np.abs(asym))) > 1e-5 * max_M + 1e-12:
            return False

        S_sym = 0.5 * (S + S.T)
        eigvals = np.linalg.eigvalsh(S_sym)
        spec_scale = float(np.max(np.abs(eigvals)))
        if float(eigvals[0]) < -1e-5 * spec_scale - 1e-12:
            return False

        return True
    except Exception:
        return False
