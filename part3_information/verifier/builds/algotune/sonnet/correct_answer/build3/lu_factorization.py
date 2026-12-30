"""Validator for lu_factorization: A = P L U with P a permutation matrix, L unit lower triangular, U upper triangular."""
import numpy as np


def _real_array(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US':
            return None
        if a.dtype.kind == 'O':
            a = np.array(x, dtype=np.float64)
        if a.dtype.kind == 'c':
            if np.any(a.imag != 0):
                return None
            a = a.real
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = _real_array(problem['matrix'])
        if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'LU' not in solution:
            return False
        lu = solution['LU']
        if not isinstance(lu, dict) or not all(k in lu for k in ('P', 'L', 'U')):
            return False
        P = _real_array(lu['P'])
        L = _real_array(lu['L'])
        U = _real_array(lu['U'])
        if P is None or L is None or U is None:
            return False
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if n == 0:
            return True
        # P: permutation matrix (exactly one 1 per row / column, zeros elsewhere)
        Pr = np.round(P)
        if np.max(np.abs(P - Pr)) > 1e-9:
            return False
        if not (np.all((Pr == 0) | (Pr == 1)) and np.all(Pr.sum(axis=0) == 1) and np.all(Pr.sum(axis=1) == 1)):
            return False
        scale = max(1.0, float(np.max(np.abs(A))))
        # L: unit lower triangular
        if np.max(np.abs(np.diag(L) - 1.0)) > 1e-9:
            return False
        if n > 1 and np.max(np.abs(np.triu(L, 1))) > 1e-9:
            return False
        # U: upper triangular
        if n > 1 and np.max(np.abs(np.tril(U, -1))) > 1e-9 * scale:
            return False
        # A = P L U
        err = np.linalg.norm(A - Pr @ (L @ U))
        if err > 1e-8 * max(1.0, np.linalg.norm(A)):
            return False
        return True
    except Exception:
        return False
