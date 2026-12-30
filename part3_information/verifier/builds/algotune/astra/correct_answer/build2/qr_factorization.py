"""Self-contained validator for qr_factorization."""

import numpy as np
from numbers import Real


def _real(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        if not all(isinstance(v, Real) for v in a.flat):
            raise ValueError('Non-numeric entry')
    elif a.dtype.kind not in 'biuf':
        raise ValueError('Expected real numbers')
    a = np.asarray(a, dtype=np.float64)
    if shape is not None and a.shape != shape:
        raise ValueError('Wrong shape')
    if finite and not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == 'b':
        raise ValueError('Boolean indices')
    a = _real(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError('Nonintegral index')
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.all(np.abs(a - b) <= atol + rtol * np.abs(b)))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    err = np.linalg.norm(a - b)
    return bool(np.isfinite(err) and err <= atol + rtol * np.linalg.norm(b))


def is_solution(problem, solution) -> bool:
    try:
        A = _real(problem['matrix'])
        m, n = A.shape
        Q = _real(solution['QR']['Q'])
        if Q.ndim != 2 or Q.shape[0] != m or not 0 <= Q.shape[1] <= m:
            return False
        k = Q.shape[1]
        R = _real(solution['QR']['R'], (k, n))
        return bool(_close(Q.T @ Q, np.eye(k), atol=1e-7)
                    and _norm_close(np.tril(R, -1), np.zeros_like(R), atol=1e-8 * max(1., np.linalg.norm(A)))
                    and _norm_close(Q @ R, A))
    except Exception:
        return False
