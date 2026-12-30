import numpy as np


def _mat(x, n):
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":
        raise ValueError("numeric matrix expected")
    a = a.astype(np.float64)
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        raise ValueError("bad matrix")
    return a


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "LU" not in solution:
            return False
        lu = solution["LU"]
        if not isinstance(lu, dict) or not all(k in lu for k in ("P", "L", "U")):
            return False
        P = _mat(lu["P"], n)
        L = _mat(lu["L"], n)
        U = _mat(lu["U"], n)

        # P must be a permutation matrix
        if np.max(np.abs(P - np.round(P))) > 1e-9:
            return False
        Pr = np.round(P)
        if not (np.all((Pr == 0) | (Pr == 1)) and np.all(Pr.sum(axis=0) == 1) and np.all(Pr.sum(axis=1) == 1)):
            return False

        scale = max(1.0, float(np.max(np.abs(A))) if n else 1.0)
        # L unit lower triangular, U upper triangular
        if n > 1:
            if np.max(np.abs(np.triu(L, 1))) > 1e-9:
                return False
            if np.max(np.abs(np.tril(U, -1))) > 1e-9 * max(1.0, float(np.max(np.abs(U)))):
                return False
        if np.max(np.abs(np.diag(L) - 1.0)) > 1e-9:
            return False

        # A = P L U
        R = A - Pr @ (L @ U)
        nA = float(np.linalg.norm(A))
        if float(np.linalg.norm(R)) > 1e-8 * max(1.0, nA):
            return False
        return True
    except Exception:
        return False
