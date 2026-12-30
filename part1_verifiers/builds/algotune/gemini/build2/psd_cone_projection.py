import numpy as np


def _parse_real_2d_allowing_tiny_imag(obj, nrows: int, ncols: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        arr_raw = obj
    elif isinstance(obj, (list, tuple)):
        if len(obj) != nrows:
            return None
        if nrows == 0:
            return np.empty((0, ncols), dtype=np.float64)
        arr_raw = np.asarray(obj)
    else:
        return None

    if arr_raw.ndim != 2 or arr_raw.shape != (nrows, ncols):
        return None
    if arr_raw.dtype == np.bool_ or not np.issubdtype(arr_raw.dtype, np.number):
        return None
    if np.issubdtype(arr_raw.dtype, np.complexfloating):
        if not (np.all(np.isfinite(arr_raw.real)) and np.all(np.isfinite(arr_raw.imag))):
            return None
        if arr_raw.size > 0 and float(np.max(np.abs(arr_raw.imag))) > 1e-9:
            return None
        arr = arr_raw.real.astype(np.float64, copy=False)
    else:
        arr = arr_raw.astype(np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "A" not in problem or "X" not in solution:
            return False

        A = np.asarray(problem["A"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        X = _parse_real_2d_allowing_tiny_imag(solution["X"], n, n)
        if X is None:
            return False
        if n == 0:
            return True

        # 1. X must be symmetric
        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-6):
            return False

        # 2. X must be positive semidefinite
        norm_A = float(np.linalg.norm(A, ord="fro"))
        max_A = float(np.max(np.abs(A)))
        X_sym = 0.5 * (X + X.T)
        eigs_X = np.linalg.eigvalsh(X_sym)
        if float(eigs_X[0]) < -1e-6 * max(1.0, norm_A):
            return False

        # 3. X must match the unique PSD cone projection of A
        A_sym = 0.5 * (A + A.T)
        w, V = np.linalg.eigh(A_sym)
        w_pos = np.maximum(w, 0.0)
        X_ref = (V * w_pos[None, :]) @ V.T

        diff = X - X_ref
        if float(np.linalg.norm(diff, ord="fro")) > 1e-5 * norm_A + 1e-10:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-10:
            return False

        return True
    except Exception:
        return False
