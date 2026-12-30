"""Standalone solution validator for randomized_svd."""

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

from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], float)
        n, m = A.shape
        k = int(problem["n_components"])
        U = _real(solution["U"], (n, k))
        S = _real(solution["S"], (k,))
        V = _real(solution["V"], (m, k))
        if np.any(S < 0):
            return False
        if not (_close(U.T @ U, np.eye(k), rtol=0, atol=1e-6) and
                _close(V.T @ V, np.eye(k), rtol=0, atol=1e-6)):
            return False
        order = np.argsort(S)[::-1]
        U, S, V = U[:, order], S[order], V[:, order]
        iterations = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        u, s, vt = randomized_svd(A, n_components=k, n_iter=iterations, random_state=42)
        # Approximate SVD is explicitly requested. Benchmark accuracy without
        # demanding the reference's random subspace, signs or repeated-value basis.
        norm = float(np.linalg.norm(A))
        small = 1e-7 * max(1.0, norm)
        # Better approximations may recover singular values underestimated by
        # the reference. The projected core below prevents inflated values.
        if np.any(S < 0.99*s - small):
            return False
        error = float(np.linalg.norm(A-(U*S) @ V.T))
        ref_error = float(np.linalg.norm(A-(u*s) @ vt))
        if not np.isfinite(error) or error > ref_error*1.01 + small:
            return False
        # A good total residual alone can hide bogus components in a large tail.
        AV = A @ V
        if not _close(U.T @ AV, np.diag(S), atol=small):
            return False
        left = np.linalg.norm(AV-U*S, axis=0)
        right = np.linalg.norm(A.T @ U-V*S, axis=0)
        ref_residual = np.maximum(np.linalg.norm(A @ vt.T-u*s, axis=0),
                                  np.linalg.norm(A.T @ u-vt.T*s, axis=0))
        # Individual reference residuals can be accidentally tiny. Compare the
        # worst normalized residual, allowing independent random subspaces.
        accuracy = max(0.01, 2*float(np.max(ref_residual / np.maximum(s, small))))
        bound = accuracy*S + small
        return bool(np.all(left <= bound) and np.all(right <= bound))
    except Exception:
        return False
