"""Validator for qr_factorization.

Solution {"QR": {"Q": m x k, "R": k x n}} with k = min(m, n) (reduced QR; for the n x (n+1) instances Q is square).
Checks: finite; Q has orthonormal columns, max |Q^T Q - I| <= 1e-7; R upper triangular (entries below the diagonal
|.| <= 1e-12 * scale); ||Q R - A||_F <= 1e-7 * max(1, ||A||_F).  Any sign convention for the diagonal of R is
accepted.
"""
import numpy as np

_ORTH_TOL = 1e-7
_TRI_TOL = 1e-12
_REC_TOL = 1e-7


def _mat(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf":
        return None
    a = a.astype(float)
    if a.shape != shape or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=float)
    if A.ndim != 2:
        return False
    m, n = A.shape
    k = min(m, n)
    if not isinstance(solution, dict) or "QR" not in solution:
        return False
    qr = solution["QR"]
    if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
        return False
    Q = _mat(qr["Q"], (m, k))
    R = _mat(qr["R"], (k, n))
    if Q is None or R is None:
        return False
    if k == 0:
        return True
    if np.max(np.abs(Q.T @ Q - np.eye(k))) > _ORTH_TOL:
        return False
    scale = max(1.0, float(np.max(np.abs(A))))
    if np.any(np.abs(np.tril(R, -1)) > _TRI_TOL * scale):
        return False
    return float(np.linalg.norm(Q @ R - A)) <= _REC_TOL * max(1.0, float(np.linalg.norm(A)))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
