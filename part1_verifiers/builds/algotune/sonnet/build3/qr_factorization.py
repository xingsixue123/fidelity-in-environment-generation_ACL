"""Validator for qr_factorization.

solution = {'QR': {'Q': ..., 'R': ...}}. Accepted iff Q (m x k) has orthonormal columns (max |Q^T Q - I| <= 1e-8),
R (k x ncols) is upper triangular (entries below the diagonal <= 1e-10 * max(1, |A|max)) and
||A - Q R||_F <= 1e-8 ||A||_F. Reduced / full factorisations and any sign convention of the diagonal of R are
accepted (the factorisation is not unique). A Q with too few columns cannot reproduce a full-rank A and fails the
residual check.
"""
import numpy as np


def _mat(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            raise ValueError
        a = a.real
    if a.dtype == object or a.dtype.kind not in "fiu":
        raise ValueError
    a = a.astype(float)
    if a.ndim != 2 or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def is_solution(problem, solution):
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        m, ncol = A.shape
        if not isinstance(solution, dict) or not isinstance(solution.get("QR"), dict):
            return False
        Q = _mat(solution["QR"]["Q"])
        R = _mat(solution["QR"]["R"])
        k = Q.shape[1]
        if Q.shape[0] != m or R.shape != (k, ncol) or k > m or k < 1:
            return False
        if np.max(np.abs(Q.T @ Q - np.eye(k))) > 1e-8:
            return False
        sc = max(1.0, float(np.max(np.abs(A))))
        if np.max(np.abs(np.tril(R, -1)), initial=0.0) > 1e-10 * sc:
            return False
        return bool(np.linalg.norm(A - Q @ R) <= 1e-8 * max(np.linalg.norm(A), 1e-300))
    except Exception:
        return False
