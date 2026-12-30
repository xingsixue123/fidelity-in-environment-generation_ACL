"""Standalone solution validator for eigenvectors_real."""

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
        A = np.asarray(problem, dtype=float)
        n = len(A)
        if not isinstance(solution, (tuple, list, np.ndarray)) or len(solution) != 2:
            return False
        w = _real(solution[0], (n,))
        V = _real(solution[1], (n, n))  # Eigenvectors are rows.
        scale = max(1.0, float(np.linalg.norm(A, ord=np.inf)))
        if np.any(w[1:] > w[:-1] + 1e-8 * scale):
            return False
        residual = A @ V.T - V.T * w
        return (_close(V @ V.T, np.eye(n), rtol=0, atol=1e-6) and
                bool(np.all(np.linalg.norm(residual, axis=0) <= 1e-6 * scale)))
    except Exception:
        return False
