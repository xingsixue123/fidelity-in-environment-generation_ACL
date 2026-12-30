import math
import numpy as np


def _parse_real_1d(obj, expected_len: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.number) or np.issubdtype(obj.dtype, np.complexfloating):
            return None
        arr = obj.astype(np.float64, copy=False)
    elif isinstance(obj, (list, tuple)):
        if len(obj) != expected_len:
            return None
        if expected_len == 0:
            return np.empty((0,), dtype=np.float64)
        arr_raw = np.asarray(obj)
        if arr_raw.ndim != 1 or arr_raw.shape[0] != expected_len:
            return None
        if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number) or np.issubdtype(arr_raw.dtype, np.complexfloating):
            return None
        arr = arr_raw.astype(np.float64, copy=False)
    else:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def _parse_real_2d(obj, nrows: int, ncols: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2 or obj.shape != (nrows, ncols):
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.number) or np.issubdtype(obj.dtype, np.complexfloating):
            return None
        arr = obj.astype(np.float64, copy=False)
    elif isinstance(obj, (list, tuple)):
        if len(obj) != nrows:
            return None
        if nrows == 0:
            return np.empty((0, ncols), dtype=np.float64)
        arr_raw = np.asarray(obj)
        if arr_raw.ndim != 2 or arr_raw.shape != (nrows, ncols):
            return None
        if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number) or np.issubdtype(arr_raw.dtype, np.complexfloating):
            return None
        arr = arr_raw.astype(np.float64, copy=False)
    else:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False

        eigenvalues = _parse_real_1d(solution[0], n)
        eigenvectors = _parse_real_2d(solution[1], n, n)
        if eigenvalues is None or eigenvectors is None:
            return False

        if n == 0:
            return True

        # Check eigenvalues sorted in descending order (tiny tie tolerance for degenerate eigenvalues)
        if n > 1:
            scale_pairs = np.maximum(1.0, np.maximum(np.abs(eigenvalues[:-1]), np.abs(eigenvalues[1:])))
            if np.any(eigenvalues[:-1] < eigenvalues[1:] - 1e-8 * scale_pairs):
                return False

        # Check rows of eigenvectors form an orthonormal set: V @ V.T == I
        gram = eigenvectors @ eigenvectors.T
        orth_err = gram - np.eye(n, dtype=np.float64)
        if float(np.max(np.abs(orth_err))) > 1e-6:
            return False
        if float(np.linalg.norm(orth_err, ord="fro")) > 1e-6 * max(1.0, math.sqrt(n)):
            return False

        # Check eigenvalue equation: A @ v_i == lambda_i * v_i for every i (v_i is row i of V)
        V_T = eigenvectors.T
        residual = A @ V_T - V_T * eigenvalues[None, :]
        norm_A = float(np.linalg.norm(A, ord="fro"))
        max_lam = float(np.max(np.abs(eigenvalues)))

        if float(np.linalg.norm(residual, ord="fro")) > 1e-6 * norm_A + 1e-10:
            return False

        # Per-vector residual check catches a single corrupted eigenpair on large matrices
        col_norms = np.linalg.norm(residual, axis=0)
        vec_scale = max(max_lam, norm_A / math.sqrt(n))
        if float(np.max(col_norms)) > 1e-6 * vec_scale + 1e-10:
            return False

        return True
    except Exception:
        return False
