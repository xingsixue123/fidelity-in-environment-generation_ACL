"""Validator for qr_factorization: A = Q R, Q with orthonormal columns, R upper triangular."""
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
        if A is None or A.ndim != 2:
            return False
        m, n = A.shape
        if not isinstance(solution, dict) or 'QR' not in solution:
            return False
        qr = solution['QR']
        if not isinstance(qr, dict) or 'Q' not in qr or 'R' not in qr:
            return False
        Q = _real_array(qr['Q'])
        R = _real_array(qr['R'])
        if Q is None or R is None or Q.ndim != 2 or R.ndim != 2:
            return False
        if Q.shape[0] != m or R.shape[1] != n or Q.shape[1] != R.shape[0]:
            return False
        k = Q.shape[1]
        # reduced (k = min(m, n)) or complete (k = m) factorisation are both fine
        if k < min(m, n) or k > m:
            return False
        if m == 0 or n == 0:
            return True
        # Q has orthonormal columns
        if np.max(np.abs(Q.T @ Q - np.eye(k))) > 1e-8:
            return False
        # R upper triangular
        scale = max(1.0, float(np.max(np.abs(A))))
        if np.max(np.abs(np.tril(R, -1))) > 1e-9 * scale:
            return False
        # A = Q R
        err = np.linalg.norm(A - Q @ np.triu(R))
        if err > 1e-8 * max(1.0, np.linalg.norm(A)):
            return False
        return True
    except Exception:
        return False
