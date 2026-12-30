import math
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
        if "A" not in problem or "B" not in problem:
            return False
        if "solution" not in solution:
            return False

        A = np.asarray(problem["A"], dtype=np.float64)
        B = np.asarray(problem["B"], dtype=np.float64)
        if A.ndim != 2 or B.ndim != 2 or A.shape != B.shape:
            return False
        if not np.all(np.isfinite(A)) or not np.all(np.isfinite(B)):
            return False
        n = A.shape[0]

        G = _parse_real_2d(solution["solution"], n, n)
        if G is None:
            return False
        if n == 0:
            return True

        # 1. Orthogonality: G^T G == I (and since square, G G^T == I)
        orth_err = G.T @ G - np.eye(n, dtype=np.float64)
        if float(np.max(np.abs(orth_err))) > 1e-6:
            return False
        if float(np.linalg.norm(orth_err, ord="fro")) > 1e-6 * max(1.0, math.sqrt(n)):
            return False

        # 2. Compute optimal Procrustes value via SVD of M = B A^T
        M = B @ A.T
        U, s, Vt = np.linalg.svd(M)
        G_ref = U @ Vt

        cand_diff = G @ A - B
        ref_diff = G_ref @ A - B
        cand_obj = float(np.sum(cand_diff * cand_diff))
        opt_obj = float(np.sum(ref_diff * ref_diff))

        ab_sq = float(np.sum(A * A) + np.sum(B * B))
        if cand_obj > opt_obj + 1e-6 * ab_sq + 1e-12:
            return False

        # 3. KKT optimality condition: G^T M must be symmetric PSD with trace == sum(singular values of M)
        #    Linearly sensitive to small orthogonal rotations around the optimum!
        GtM = G.T @ M
        norm_M = float(np.linalg.norm(M, ord="fro"))
        if float(np.linalg.norm(GtM - GtM.T, ord="fro")) > 1e-5 * norm_M + 1e-10:
            return False

        nuc_norm = float(np.sum(s))
        tr_GtM = float(np.trace(GtM))
        if tr_GtM < nuc_norm - 1e-5 * nuc_norm - 1e-10:
            return False

        return True
    except Exception:
        return False
