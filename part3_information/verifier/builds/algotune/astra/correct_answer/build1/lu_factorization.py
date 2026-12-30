"""Standalone solution validator for lu_factorization."""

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
        n = len(A)
        factors = solution["LU"]
        P = _real(factors["P"], (n, n), boolean=True)
        L = _real(factors["L"], (n, n))
        U = _real(factors["U"], (n, n))
        perm = np.rint(P)
        if (not _close(P, perm, rtol=0, atol=1e-8) or
            np.any((perm != 0) & (perm != 1)) or
            not np.all(perm.sum(axis=0) == 1) or not np.all(perm.sum(axis=1) == 1)):
            return False
        if (not _close(np.diag(L), np.ones(n), rtol=0, atol=1e-7) or
            not _close(np.triu(L, 1), np.zeros_like(L), rtol=0, atol=1e-8) or
            not _close(np.tril(U, -1), np.zeros_like(U), rtol=0, atol=1e-8)):
            return False
        # Applying an exact permutation by indexing avoids an unnecessary cubic
        # product. Ordinarily the factors also have exact triangular structure.
        exact_L = np.tril(L, -1) + np.eye(n)
        exact_U = np.triu(U)
        atol = 1e-7 * max(1.0, float(np.max(np.abs(A))))
        product = L @ U
        row_order = np.argmax(perm, axis=1)
        reconstructed = product[row_order] if np.array_equal(P, perm) else P @ product
        if not _close(reconstructed, A, atol=atol):
            return False
        if np.array_equal(L, exact_L) and np.array_equal(U, exact_U):
            return _close(product[row_order], A, atol=atol)
        return _close((exact_L @ exact_U)[row_order], A, atol=atol)
    except Exception:
        return False
