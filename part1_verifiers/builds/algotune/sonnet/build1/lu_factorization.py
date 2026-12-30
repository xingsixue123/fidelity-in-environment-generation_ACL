"""Validator for lu_factorization: A = P @ L @ U with P a permutation matrix, L unit lower triangular,
U upper triangular."""
import numpy as np


def _real_matrix(x):
    a = np.asarray(x)
    if a.dtype.kind == 'c':
        if np.any(a.imag != 0):
            raise ValueError('complex')
        a = a.real
    if a.dtype.kind not in 'fiu':
        raise ValueError('non numeric')
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError('non finite')
    return a


def is_solution(problem, solution):
    try:
        A = _real_matrix(problem['matrix'])
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'LU' not in solution:
            return False
        lu = solution['LU']
        if not isinstance(lu, dict):
            return False
        P = _real_matrix(lu['P'])
        L = _real_matrix(lu['L'])
        U = _real_matrix(lu['U'])
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        scale = max(np.linalg.norm(A), 1e-300)
        # P must be a permutation matrix (entries 0/1, exactly one 1 per row and column)
        if np.max(np.abs(P - np.round(P))) > 1e-9:
            return False
        Pr = np.round(P)
        if not (np.all((Pr == 0) | (Pr == 1)) and np.all(Pr.sum(axis=0) == 1) and np.all(Pr.sum(axis=1) == 1)):
            return False
        # L unit lower triangular, U upper triangular (tolerance only for round-off noise)
        lscale = max(1.0, np.max(np.abs(L)))
        uscale = max(1.0, np.max(np.abs(U)))
        if np.max(np.abs(np.triu(L, 1)), initial=0.0) > 1e-12 * lscale:
            return False
        if np.max(np.abs(np.diag(L) - 1.0), initial=0.0) > 1e-9:
            return False
        if np.max(np.abs(np.tril(U, -1)), initial=0.0) > 1e-12 * max(uscale, scale):
            return False
        # reconstruction
        L2 = np.tril(L, -1) + np.eye(n)
        U2 = np.triu(U)
        R = Pr @ (L2 @ U2) - A
        if np.linalg.norm(R) > 1e-9 * scale:
            return False
        return True
    except Exception:
        return False
