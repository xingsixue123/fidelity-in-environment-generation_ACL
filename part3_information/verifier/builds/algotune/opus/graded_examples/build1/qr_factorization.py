"""Validator for qr_factorization.

solution = {"QR": {"Q": Q, "R": R}} for A of shape (n, m) (here m = n + 1). Accept iff (k = min(n, m))
  * Q is a finite n x k matrix with orthonormal columns: max |Q^T Q - I| <= 1e-7,
  * R is a finite k x m upper-triangular matrix (strictly-lower entries <= 1e-7 * max(1, max|R|)),
  * ||Q R - A||_F <= 1e-7 * ||A||_F.
Any valid QR factorization is accepted (signs of the columns of Q / rows of R are not fixed).
"""
import numpy as np

_TOL = 1e-7


def _mat(obj, shape):
    if obj is None or isinstance(obj, (str, bytes, dict)):
        return None
    try:
        a = np.asarray(obj)
    except Exception:
        return None
    if a.dtype.kind not in "iuf" or a.shape != shape:
        return None
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2:
            return False
        n, m = A.shape
        k = min(n, m)
        if not isinstance(solution, dict) or "QR" not in solution:
            return False
        qr = solution["QR"]
        if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
            return False
        Q = _mat(qr["Q"], (n, k))
        R = _mat(qr["R"], (k, m))
        if Q is None or R is None:
            return False
        if k == 0:
            return True
        if np.max(np.abs(Q.T @ Q - np.eye(k))) > _TOL:
            return False
        if np.any(np.abs(np.tril(R, -1)) > _TOL * max(1.0, float(np.max(np.abs(R))))):
            return False
        nA = float(np.linalg.norm(A))
        return bool(float(np.linalg.norm(Q @ R - A)) <= _TOL * max(nA, 1e-300))
    except Exception:
        return False
