"""Validator for eigenvectors_real."""

from __future__ import annotations

from typing import Any

import numpy as np


def _parse_real_array(obj: Any, expected_ndim: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != expected_ndim:
        return None
    if arr.size == 0:
        return arr.astype(np.float64)
    if not (np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating)):
        return None
    # Guard against mixed bool+int/float Python lists
    if isinstance(obj, (list, tuple)):
        if expected_ndim == 1:
            if any(isinstance(v, (bool, np.bool_)) for v in obj):
                return None
        elif expected_ndim == 2:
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
        A = np.asarray(problem, dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False

        raw_vals, raw_vecs = solution
        eigvals = _parse_real_array(raw_vals, 1)
        if eigvals is None or eigvals.shape != (n,):
            return False

        if n == 0:
            if isinstance(raw_vecs, (list, tuple)) and len(raw_vecs) == 0:
                return True
            if isinstance(raw_vecs, np.ndarray) and raw_vecs.shape == (0, 0):
                return True
            return False

        V = _parse_real_array(raw_vecs, 2)
        if V is None or V.shape != (n, n):
            return False

        # In this task, V[i, :] is the i-th eigenvector corresponding to eigvals[i].
        # 1. Check orthonormality: V @ V.T == I_n
        gram_err = V @ V.T - np.eye(n)
        if float(np.max(np.abs(gram_err))) > 1e-5:
            return False
        if float(np.linalg.norm(gram_err, ord="fro")) > 1e-5 * np.sqrt(n):
            return False

        # 2. Check eigenvalue magnitude sanity (max |lambda_i| <= ||A||_F)
        norm_A_fro = float(np.linalg.norm(A, ord="fro"))
        max_eig = float(np.max(np.abs(eigvals)))
        if max_eig > norm_A_fro + 1e-5 * norm_A_fro + 1e-12:
            return False

        scale = max(max_eig, 1e-12)

        # 3. Check descending order of eigenvalues
        if n > 1 and np.any(np.diff(eigvals) > 1e-8 * max(max_eig, 1e-12) + 1e-12):
            return False

        # 4. Check eigenpair residual A v_i = lambda_i v_i for every eigenvector
        # Note: rows of V are eigenvectors, so columns of V.T are eigenvectors.
        residuals = A @ V.T - V.T * eigvals[None, :]
        per_vec_err = np.linalg.norm(residuals, axis=0)
        if float(np.max(per_vec_err)) > 1e-5 * scale + 1e-12:
            return False
        if float(np.linalg.norm(residuals, ord="fro")) > 1e-5 * norm_A_fro + 1e-12:
            return False

        return True
    except Exception:
        return False
