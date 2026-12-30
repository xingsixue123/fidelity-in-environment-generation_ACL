"""Validator for qr_factorization: A = Q R, Q with orthonormal columns, R upper triangular
(reduced form: Q is m x k, R is k x p with k = min(m, p))."""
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
        if A.ndim != 2:
            return False
        m, p = A.shape
        k = min(m, p)
        if not isinstance(solution, dict) or 'QR' not in solution:
            return False
        qr = solution['QR']
        if not isinstance(qr, dict):
            return False
        Q = _real_matrix(qr['Q'])
        R = _real_matrix(qr['R'])
        if Q.shape != (m, k) or R.shape != (k, p):
            return False
        scale = max(np.linalg.norm(A), 1e-300)
        # orthonormal columns
        G = Q.T @ Q - np.eye(k)
        if np.max(np.abs(G), initial=0.0) > 1e-8:
            return False
        # upper triangular R (only round-off noise allowed below the diagonal)
        if np.max(np.abs(np.tril(R, -1)), initial=0.0) > 1e-10 * scale:
            return False
        if np.linalg.norm(Q @ np.triu(R) - A) > 1e-9 * scale:
            return False
        return True
    except Exception:
        return False
