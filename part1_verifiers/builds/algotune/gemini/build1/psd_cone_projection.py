"""Validator for the psd_cone_projection task."""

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
    """Validate projection X of symmetric matrix A onto the symmetric PSD cone."""
    try:
        if not isinstance(problem, dict) or "A" not in problem:
            return False
        A = np.asarray(problem["A"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        if not isinstance(solution, dict) or "X" not in solution:
            return False

        X = _to_real_matrix(solution["X"], (n, n))
        if X is None:
            return False

        if n == 0:
            return True

        A_sym = 0.5 * (A + A.T)
        fro_A = float(np.linalg.norm(A_sym, "fro"))
        max_A = float(np.max(np.abs(A_sym)))

        # 1. X must be symmetric.
        if float(np.linalg.norm(X - X.T, "fro")) > 1e-5 * fro_A + 1e-12:
            return False
        if float(np.max(np.abs(X - X.T))) > 1e-5 * max_A + 1e-12:
            return False

        # 2. Exact unique PSD projection via eigendecomposition of symmetric A.
        eigvals, eigvecs = np.linalg.eigh(A_sym)
        X_ref = (eigvecs * np.maximum(eigvals, 0.0)) @ eigvecs.T

        diff = X - X_ref
        if float(np.linalg.norm(diff, "fro")) > 1e-5 * fro_A + 1e-12:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-12:
            return False

        return True
    except Exception:
        return False
