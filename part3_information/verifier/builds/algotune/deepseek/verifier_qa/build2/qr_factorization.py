"""Validator for the QR factorization task."""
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
        if A.ndim != 2 or A.shape[0] == 0 or A.shape[1] == 0:
            return False
        if not np.all(np.isfinite(A)):
            return False
        m, ncols = A.shape
        p = min(m, ncols)
        if not isinstance(solution, dict) or 'QR' not in solution:
            return False
        qr = solution['QR']
        if not isinstance(qr, dict) or 'Q' not in qr or 'R' not in qr:
            return False
        Q = _matrix(qr['Q'])
        R = _matrix(qr['R'])
        if Q is None or R is None:
            return False
        if Q.shape != (m, p) or R.shape != (p, ncols):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
            return False
        if np.max(np.abs(Q.T @ Q - np.eye(p))) > 1e-6:
            return False
        if np.max(np.abs(Q @ R - A)) > 1e-6:
            return False
        # Leading p x p block of R must be upper triangular.
        if np.max(np.abs(np.tril(R[:, :p], k=-1))) > 1e-6:
            return False
        return True
    except Exception:
        return False
