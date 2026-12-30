"""Standalone solution validator for procrustes."""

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
        A, B = np.asarray(problem["A"], float), np.asarray(problem["B"], float)
        n = len(A)
        G = _real(solution["solution"], (n, n))
        if not _close(G.T @ G, np.eye(n), rtol=0, atol=1e-6):
            return False
        M = B @ A.T
        optimum = float(np.linalg.svd(M, compute_uv=False).sum())
        achieved = float(np.sum(G * M))
        return bool(np.isfinite(achieved) and
                    abs(achieved - optimum) <= 1e-6 * max(1.0, optimum))
    except Exception:
        return False
