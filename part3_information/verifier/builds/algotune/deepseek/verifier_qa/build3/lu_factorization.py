import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not np.all(np.isfinite(A)):
            return False

        if not isinstance(solution, dict) or 'LU' not in solution:
            return False
        lu = solution['LU']
        if not isinstance(lu, dict) or any(k not in lu for k in ('P', 'L', 'U')):
            return False
        P = np.asarray(lu['P'], dtype=float)
        L = np.asarray(lu['L'], dtype=float)
        U = np.asarray(lu['U'], dtype=float)
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
            return False

        # P must be a genuine permutation matrix.
        if np.any(np.abs(P - np.round(P)) > 1e-8):
            return False
        Pr = np.round(P)
        if np.any(Pr < 0) or np.any(Pr > 1):
            return False
        if np.any(np.abs(Pr.sum(axis=1) - 1.0) > 1e-8):
            return False
        if np.any(np.abs(Pr.sum(axis=0) - 1.0) > 1e-8):
            return False

        # Triangular structure (diagonals deliberately unconstrained).
        if np.any(np.abs(np.triu(L, 1)) > 1e-8):
            return False
        if np.any(np.abs(np.tril(U, -1)) > 1e-8):
            return False

        if not np.allclose(P @ L @ U, A, rtol=1e-6, atol=1e-6):
            return False
        return True
    except Exception:
        return False
