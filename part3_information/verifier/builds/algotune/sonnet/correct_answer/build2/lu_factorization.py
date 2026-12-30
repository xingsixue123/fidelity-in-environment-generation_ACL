import numpy as np


def _real_matrix(x):
    try:
        if isinstance(x, (str, bytes, dict)) or x is None:
            return None
        a = np.asarray(x)
        if a.dtype.kind not in "iuf":
            return None
        a = a.astype(np.float64)
        if a.ndim != 2 or not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = _real_matrix(problem["matrix"])
        if A is None or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "LU" not in solution:
            return False
        lu = solution["LU"]
        if not isinstance(lu, dict) or not all(k in lu for k in ("P", "L", "U")):
            return False
        P = _real_matrix(lu["P"])
        L = _real_matrix(lu["L"])
        U = _real_matrix(lu["U"])
        if P is None or L is None or U is None:
            return False
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        # P must be a permutation matrix (entries exactly 0/1 up to tiny noise)
        if np.max(np.abs(P - np.round(P))) > 1e-12:
            return False
        Pr = np.round(P)
        if not (np.all((Pr == 0) | (Pr == 1)) and np.all(Pr.sum(0) == 1) and np.all(Pr.sum(1) == 1)):
            return False
        scale = max(1.0, float(np.max(np.abs(A)))) if n else 1.0
        # L unit lower triangular, U upper triangular
        if np.max(np.abs(np.diag(L) - 1.0)) > 1e-10:
            return False
        if n > 1:
            if np.max(np.abs(np.triu(L, 1))) > 1e-10 * max(1.0, float(np.max(np.abs(L)))):
                return False
            if np.max(np.abs(np.tril(U, -1))) > 1e-10 * max(1.0, float(np.max(np.abs(U)))):
                return False
        # A = P L U
        R = Pr @ L @ U - A
        fro_A = float(np.linalg.norm(A))
        if float(np.linalg.norm(R)) > 1e-8 * max(1.0, fro_A):
            return False
        return True
    except Exception:
        return False
