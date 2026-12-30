"""Standalone solution validator for pca."""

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

from scipy.linalg import eigvalsh


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["X"], dtype=float)
        A = A - A.mean(axis=0)
        k, d = int(problem["n_components"]), A.shape[1]
        V = _real(solution, (k, d))
        if not _close(V @ V.T, np.eye(k), rtol=0, atol=1e-6):
            return False
        C = A.T @ A
        top = eigvalsh(C, subset_by_index=[d-k, d-1])
        optimal = float(np.sum(top))
        captured = float(np.sum((A @ V.T) ** 2))
        if not np.isfinite(captured) or abs(captured - optimal) > 1e-6 * max(1.0, optimal):
            return False
        # The row space, rather than any particular signs or basis, is the answer.
        CV = C @ V.T
        residual = CV - V.T @ (V @ CV)
        return bool(np.linalg.norm(residual) <= 1e-5 * max(1.0, np.linalg.norm(C)))
    except Exception:
        return False
