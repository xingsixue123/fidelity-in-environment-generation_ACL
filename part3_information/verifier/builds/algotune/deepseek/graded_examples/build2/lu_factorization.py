import numpy as np


def _matrix(x):
    return np.asarray(x, dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        A = _matrix(problem['matrix'])
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'LU' not in solution:
            return False
        lu = solution['LU']
        if not isinstance(lu, dict) or not all(k in lu for k in ('P', 'L', 'U')):
            return False
        P = _matrix(lu['P'])
        L = _matrix(lu['L'])
        U = _matrix(lu['U'])
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
            return False

        # P is a permutation matrix.
        if np.any(P < -1e-9) or np.any(P > 1.0 + 1e-9):
            return False
        if not np.allclose(P.sum(axis=0), 1.0, atol=1e-7) or not np.allclose(P.sum(axis=1), 1.0, atol=1e-7):
            return False
        if not np.allclose(P, np.round(P), atol=1e-7):
            return False

        scale = max(1.0, float(np.max(np.abs(A))))
        # L is unit lower triangular, U is upper triangular.
        if not np.allclose(np.triu(L, 1), 0.0, rtol=0.0, atol=1e-8 * scale):
            return False
        if not np.allclose(np.diag(L), 1.0, rtol=0.0, atol=1e-7):
            return False
        if not np.allclose(np.tril(U, -1), 0.0, rtol=0.0, atol=1e-8 * scale):
            return False

        return np.allclose(P @ L @ U, A, rtol=1e-6, atol=1e-8 * scale)
    except Exception:
        return False
