"""Validator for the LU factorization task."""
import numpy as np


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def _matrix(x):
    if not _is_seq(x):
        return None
    try:
        a = _numeric_array(x)
    except Exception:
        return None
    if a is None or a.ndim != 2:
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or 'matrix' not in problem:
            return False
        A = np.asarray(problem['matrix'], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0:
            return False
        if not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'LU' not in solution:
            return False
        lu = solution['LU']
        if not isinstance(lu, dict):
            return False
        if not all(key in lu for key in ('P', 'L', 'U')):
            return False
        P = _matrix(lu['P'])
        L = _matrix(lu['L'])
        U = _matrix(lu['U'])
        if P is None or L is None or U is None:
            return False
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
            return False

        # P must be a permutation matrix.
        nearest = np.round(P)
        if np.max(np.abs(P - nearest)) > 1e-8:
            return False
        if not np.all((nearest == 0.0) | (nearest == 1.0)):
            return False
        if np.max(np.abs(nearest.sum(axis=0) - 1.0)) > 1e-6:
            return False
        if np.max(np.abs(nearest.sum(axis=1) - 1.0)) > 1e-6:
            return False

        # Triangular structure (diagonals are unconstrained).
        if np.max(np.abs(np.triu(L, k=1))) > 1e-8:
            return False
        if np.max(np.abs(np.tril(U, k=-1))) > 1e-8:
            return False

        PLU = P @ L @ U
        if not np.all(np.abs(PLU - A) <= 1e-6 + 1e-6 * np.abs(A)):
            return False
        return True
    except Exception:
        return False
