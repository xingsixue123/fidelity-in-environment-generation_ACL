"""Validator for the qr_factorization task (numpy only).

solution = {'QR': {'Q': Q, 'R': R}}; Q is m x q with orthonormal columns (max |Q^T Q - I| <= 1e-6), R is q x p with
zeros below its diagonal (max |tril(R, -1)| <= 1e-6) and Q R = A (max abs difference <= 1e-6).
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
    if A.ndim != 2 or A.size == 0 or not np.all(np.isfinite(A)):
        return False
    m, p = A.shape
    if not isinstance(solution, dict):
        return False
    qr = dict.get(solution, 'QR')
    if not isinstance(qr, dict):
        return False
    Q = _real(dict.get(qr, 'Q'))
    R = _real(dict.get(qr, 'R'))
    if Q is None or R is None or Q.ndim != 2 or R.ndim != 2:
        return False
    q = Q.shape[1]
    if Q.shape[0] != m or R.shape != (q, p) or q < 1 or q > m:
        return False
    if np.max(np.abs(Q.T @ Q - np.eye(q))) > 1e-6:
        return False
    if np.max(np.abs(np.tril(R, -1))) > 1e-6:
        return False
    if np.max(np.abs(Q @ R - A)) > 1e-6:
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
