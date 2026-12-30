import numpy as np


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
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "matrix" not in problem or "LU" not in solution:
            return False
        lu_dict = solution["LU"]
        if not isinstance(lu_dict, dict):
            return False
        for key in ("P", "L", "U"):
            if key not in lu_dict:
                return False

        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]

        P = _parse_real_2d(lu_dict["P"], n, n)
        L = _parse_real_2d(lu_dict["L"], n, n)
        U = _parse_real_2d(lu_dict["U"], n, n)
        if P is None or L is None or U is None:
            return False

        if n == 0:
            return True

        # 1. P must be a permutation matrix (entries in {0, 1}, row/col sums == 1)
        if float(np.max(np.minimum(np.abs(P), np.abs(P - 1.0)))) > 1e-6:
            return False
        if float(np.max(np.abs(np.sum(P, axis=0) - 1.0))) > 1e-6:
            return False
        if float(np.max(np.abs(np.sum(P, axis=1) - 1.0))) > 1e-6:
            return False

        # 2. L must be unit lower triangular (strictly upper triangle == 0, diagonal == 1)
        L_upper = np.triu(L, k=1)
        norm_L = float(np.linalg.norm(L, ord="fro"))
        max_L = float(np.max(np.abs(L)))
        if float(np.linalg.norm(L_upper, ord="fro")) > 1e-6 * norm_L + 1e-10:
            return False
        if float(np.max(np.abs(L_upper))) > 1e-6 * max_L + 1e-10:
            return False
        if float(np.max(np.abs(np.diag(L) - 1.0))) > 1e-6:
            return False

        # 3. U must be upper triangular (strictly lower triangle == 0)
        U_lower = np.tril(U, k=-1)
        norm_U = float(np.linalg.norm(U, ord="fro"))
        max_U = float(np.max(np.abs(U)))
        if float(np.linalg.norm(U_lower, ord="fro")) > 1e-6 * norm_U + 1e-10:
            return False
        if float(np.max(np.abs(U_lower))) > 1e-6 * max_U + 1e-10:
            return False

        # 4. Reconstruction: A == P @ L @ U
        residual = P @ L @ U - A
        norm_A = float(np.linalg.norm(A, ord="fro"))
        max_A = float(np.max(np.abs(A)))
        if float(np.linalg.norm(residual, ord="fro")) > 1e-6 * norm_A + 1e-10:
            return False
        if float(np.max(np.abs(residual))) > 1e-6 * max_A + 1e-10:
            return False

        return True
    except Exception:
        return False
