"""Validator for qr_factorization.

solution = {"QR": {"Q": ..., "R": ...}}.  Q (m x q) must have orthonormal columns (max |Q^T Q - I| <= 1e-8), R (q x N) must be
upper triangular (entries below the diagonal <= 1e-8 * max(1, max|R|)), and ||A - Q R||_F <= 1e-9 ||A||_F.  For the n x (n+1)
matrices of this task this forces the reduced factorisation (Q n x n, R n x (n+1)); any sign convention is accepted.
"""
import numpy as np


def _mat(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USVc":
        raise ValueError
    a = a.astype(float)
    if a.ndim != 2 or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=float)
    if A.ndim != 2 or not np.all(np.isfinite(A)):
        return False
    m, N = A.shape
    if not isinstance(solution, dict) or "QR" not in solution:
        return False
    qr = solution["QR"]
    if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
        return False
    Q = _mat(qr["Q"])
    R = _mat(qr["R"])
    q = Q.shape[1]
    if Q.shape[0] != m or R.shape != (q, N) or q > m or q < 1:
        return False
    if np.max(np.abs(Q.T @ Q - np.eye(q))) > 1e-8:
        return False
    rscale = max(1.0, float(np.max(np.abs(R))))
    low = np.tril(R, -1)
    if np.max(np.abs(low)) > 1e-8 * rscale:
        return False
    return float(np.linalg.norm(A - Q @ R)) <= 1e-9 * max(float(np.linalg.norm(A)), 1e-300) + 1e-14


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):
            return bool(_check(problem, solution))
    except Exception:
        return False
