"""Standalone solution validator for matrix_sqrt."""

import numpy as np
from numbers import Real


def _close(a, b, rtol=1e-6, atol=1e-8):
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.shape == b.shape and np.all(np.isfinite(a)) and
                np.all(np.isfinite(b)) and np.allclose(a, b, rtol=rtol, atol=atol))

from scipy.linalg import sqrtm


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=np.complex128)
        raw = solution["sqrtm"]["X"]
        if not isinstance(raw, (list, tuple, np.ndarray)):
            return False
        raw_array = np.asarray(raw)
        if raw_array.dtype.kind == "b":
            return False
        if raw_array.dtype.kind == "O" and any(
                not isinstance(x, (Real, complex, str, np.number)) or
                isinstance(x, (bool, np.bool_)) for x in raw_array.flat):
            return False
        X = np.asarray(raw, dtype=np.complex128)
        if X.shape != A.shape or not np.all(np.isfinite(X)):
            return False
        target = np.asarray(sqrtm(A), dtype=np.complex128)
        # Squaring alone would accept every nonprincipal sign choice.
        return (_close(X @ X, A, atol=1e-7 * max(1.0, float(np.max(np.abs(A))))) and
                _close(X, target, atol=1e-8 * max(1.0, float(np.max(np.abs(target))))))
    except Exception:
        return False
