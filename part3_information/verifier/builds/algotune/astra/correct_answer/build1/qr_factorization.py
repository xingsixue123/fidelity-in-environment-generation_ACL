"""Standalone solution validator for qr_factorization."""

import numpy as np
from numbers import Real


def _real(value, shape=None, *, finite=True, boolean=False):
    """Read numeric data without silently discarding imaginary parts or coercing text."""
    if not isinstance(value, (list, tuple, np.ndarray, Real)):
        raise ValueError("not numeric data")
    raw = np.asarray(value)
    if shape is not None and raw.shape != shape:
        raise ValueError("wrong shape")
    if raw.dtype.kind == "O":
        if any(not isinstance(x, Real) or
               (not boolean and isinstance(x, (bool, np.bool_))) for x in raw.flat):
            raise ValueError("not real numbers")
    elif raw.dtype.kind not in ("biuf" if boolean else "iuf"):
        raise ValueError("not real numbers")
    a = raw.astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("nonfinite data")
    return a


def _close(a, b, rtol=1e-6, atol=1e-8):
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.shape == b.shape and np.all(np.isfinite(a)) and
                np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        m, n = A.shape
        Q = _real(solution["QR"]["Q"])
        if Q.ndim != 2 or Q.shape[0] != m or not min(m, n) <= Q.shape[1] <= m:
            return False
        k = Q.shape[1]
        R = _real(solution["QR"]["R"], (k, n))
        scale = max(1.0, float(np.max(np.abs(A))))
        return (_close(Q.T @ Q, np.eye(k), rtol=0, atol=1e-6) and
                _close(np.tril(R, -1), np.zeros_like(R), rtol=0, atol=1e-8 * scale) and
                _close(Q @ R, A, atol=1e-7 * scale))
    except Exception:
        return False
