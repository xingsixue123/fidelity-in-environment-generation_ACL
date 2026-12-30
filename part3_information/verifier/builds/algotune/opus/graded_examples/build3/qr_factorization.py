"""Validator for qr_factorization (A is n x m; reduced QR: Q n x k, R k x m, k = min(n, m)).

Accepted iff solution["QR"] holds finite Q (n x k) with orthonormal columns (|Q^T Q - I| <= 1e-9 entrywise),
R (k x m) upper triangular (entries below the diagonal <= 1e-12 relative), and ||Q R - A||_F <= 1e-9 ||A||_F.
Any sign convention is accepted.
"""
import numpy as np

_ORTH_TOL = 1e-9
_RECON_TOL = 1e-9
_STRUCT_TOL = 1e-12


def _mat(x, shape):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf" or a.shape != shape:
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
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
    if np.max(np.abs(Q.T @ Q - np.eye(k)), initial=0.0) > _ORTH_TOL:
        return False
    Rmax = max(1.0, float(np.max(np.abs(R), initial=0.0)))
    if np.max(np.abs(np.tril(R, -1)), initial=0.0) > _STRUCT_TOL * Rmax:
        return False
    normA = np.linalg.norm(A)
    return bool(np.linalg.norm(Q @ np.triu(R) - A) <= _RECON_TOL * max(normA, 1e-300))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
