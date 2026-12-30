"""Validator for the eigenvectors_real task."""

from __future__ import annotations

import numpy as np


def _has_bool_seq(obj, ndim: int) -> bool:
    if isinstance(obj, np.ndarray):
        return bool(obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_))
    if not isinstance(obj, (list, tuple)):
        return True
    if ndim == 1:
        types = set(map(type, obj))
        return bool in types or np.bool_ in types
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


def _to_real_array(obj, ndim: int) -> np.ndarray | None:
    """Convert a list/tuple/ndarray to a finite float64 array with exact ndim."""
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.ndim != ndim:
        return None
    if arr.dtype == object or arr.dtype == np.bool_ or np.issubdtype(arr.dtype, np.bool_):
        return None
    if np.iscomplexobj(arr):
        return None
    if arr.size > 0 and not (
        np.issubdtype(arr.dtype, np.floating) or np.issubdtype(arr.dtype, np.integer)
    ):
        return None
    if not isinstance(obj, np.ndarray) and arr.size > 0 and _has_bool_seq(obj, ndim):
        return None
    try:
        arr = arr.astype(np.float64, copy=False)
    except Exception:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    """Validate eigenvalues (descending) and orthonormal eigenvectors of a real symmetric matrix."""
    try:
        A = np.asarray(problem, dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False

        raw_eigvals, raw_eigvecs = solution[0], solution[1]

        if n == 0:
            ev = _to_real_array(raw_eigvals, 1)
            if ev is None or ev.shape != (0,):
                return False
            if isinstance(raw_eigvecs, (list, tuple)) and len(raw_eigvecs) == 0:
                return True
            vecs = _to_real_array(raw_eigvecs, 2)
            return bool(vecs is not None and vecs.shape == (0, 0))

        eigvals = _to_real_array(raw_eigvals, 1)
        eigvecs = _to_real_array(raw_eigvecs, 2)
        if eigvals is None or eigvecs is None:
            return False
        if eigvals.shape != (n,) or eigvecs.shape != (n, n):
            return False

        # 1. Descending order of eigenvalues (allow tiny numerical noise on equal eigenvalues).
        max_eig = float(np.max(np.abs(eigvals)))
        if n > 1 and np.any(np.diff(eigvals) > 1e-9 * max_eig + 1e-12):
            return False

        # 2. Orthonormality of rows: eigvecs[i] is the i-th eigenvector.
        gram_err = eigvecs @ eigvecs.T - np.eye(n, dtype=np.float64)
        tol_orth = 1e-5
        if float(np.max(np.abs(gram_err))) > tol_orth:
            return False
        if float(np.linalg.norm(gram_err, "fro")) > tol_orth * np.sqrt(n):
            return False

        # 3. Eigenpair equation: A @ v_i == lambda_i * v_i for every i.
        # Since rows of eigvecs are v_i, columns of eigvecs.T are v_i.
        V_T = eigvecs.T
        residual = A @ V_T - V_T * eigvals[np.newaxis, :]
        norm_A = float(np.linalg.norm(A, "fro"))
        tol_res = 1e-5

        # Per-vector check catches a single corrupted eigenvector even for large n.
        col_norms = np.linalg.norm(residual, axis=0)
        if float(np.max(col_norms)) > tol_res * max(max_eig, norm_A / np.sqrt(n)) + 1e-12:
            return False
        if float(np.linalg.norm(residual, "fro")) > tol_res * norm_A + 1e-12:
            return False

        return True
    except Exception:
        return False
