"""Validator for the lu_factorization task (numpy only).

Checks, for solution {'LU': {'P','L','U'}}: all three are finite real n x n arrays; P is a permutation matrix (every
entry within 1e-8 of 0 or 1, exactly one 1 per row and column); L has zeros above its diagonal and U zeros below
its diagonal (within 1e-8; the diagonals are unconstrained, L need not have a unit diagonal); P@L@U equals A with
rtol = atol = 1e-6.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real(x):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.array(problem['matrix'], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0 or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    if not isinstance(solution, dict):
        return False
    lu = dict.get(solution, 'LU')
    if not isinstance(lu, dict):
        return False
    P = _real(dict.get(lu, 'P'))
    L = _real(dict.get(lu, 'L'))
    U = _real(dict.get(lu, 'U'))
    if P is None or L is None or U is None:
        return False
    if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
        return False
    if np.any(np.minimum(np.abs(P), np.abs(P - 1.0)) > 1e-8):
        return False
    Pr = np.round(P)
    if not (np.all(Pr.sum(axis=0) == 1) and np.all(Pr.sum(axis=1) == 1)):
        return False
    if np.max(np.abs(np.triu(L, 1))) > 1e-8 or np.max(np.abs(np.tril(U, -1))) > 1e-8:
        return False
    R = P @ L @ U
    if np.any(np.abs(R - A) > 1e-6 + 1e-6 * np.abs(A)):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
