"""Standalone solution validator for lasso."""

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


def is_solution(problem, solution) -> bool:
    try:
        X, y = np.asarray(problem["X"], float), np.asarray(problem["y"], float)
        n, d = X.shape
        w = _real(solution, (d,))
        residual = y - X @ w
        primal = float(residual @ residual / (2*n) + 0.1*np.sum(np.abs(w)))
        correlation = X.T @ residual / n
        scale = max(1.0, float(np.max(np.abs(correlation))) / 0.1)
        theta = residual / (n*scale)
        dual = float(y @ theta - n/2 * (theta @ theta))
        # Same dual-gap scale as sklearn's default tol=1e-4, without comparing
        # coefficients (the optimum need not have a unique coefficient vector).
        tolerance = 1e-4 * float(y @ y / n) + 1e-10
        gap = primal - dual
        return bool(np.isfinite(gap) and -1e-9 <= gap <= tolerance)
    except Exception:
        return False
