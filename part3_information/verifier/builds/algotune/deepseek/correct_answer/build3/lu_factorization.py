import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem['matrix'], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        lu = solution['LU']
        if not isinstance(lu, dict):
            return False
        P = np.asarray(lu['P'], dtype=float)
        L = np.asarray(lu['L'], dtype=float)
        U = np.asarray(lu['U'], dtype=float)
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
            return False
        tol = 1e-6 * (1.0 + float(np.max(np.abs(A)))) if n else 1e-8
        # P is a permutation matrix.
        if np.max(np.abs(P - np.round(P))) > tol:
            return False
        Pr = np.round(P)
        if not np.all(Pr.sum(axis=0) == 1) or not np.all(Pr.sum(axis=1) == 1):
            return False
        if np.any(Pr < 0) or np.any(Pr > 1):
            return False
        # L is unit lower triangular.
        for i in range(n):
            if abs(L[i, i] - 1.0) > tol:
                return False
            for j in range(i + 1, n):
                if abs(L[i, j]) > tol:
                    return False
        # U is upper triangular.
        for i in range(n):
            for j in range(i):
                if abs(U[i, j]) > tol:
                    return False
        err = np.linalg.norm(A - Pr @ L @ U)
        scale = 1.0 + np.linalg.norm(A) + np.linalg.norm(L) * np.linalg.norm(U)
        return err <= 1e-6 * scale
    except Exception:
        return False
