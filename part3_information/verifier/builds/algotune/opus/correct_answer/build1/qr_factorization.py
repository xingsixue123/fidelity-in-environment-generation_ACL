"""Validator for the qr_factorization task.

For A of shape (n, m) (m = n + 1 for generated instances) a reduced QR factorisation is expected:
Q of shape (n, k), R of shape (k, m) with k = min(n, m); Q has orthonormal columns, R is upper triangular and
Q @ R reproduces A.  Any sign convention is accepted.
"""
import numpy as np

ORTH_TOL = 1e-8     # max |Q^T Q - I|
TRI_RTOL = 1e-12    # sub-diagonal entries of R relative to max |R|
RECON_RTOL = 1e-8   # ||Q R - A||_F <= RECON_RTOL * ||A||_F


def _real_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    try:
        arr = np.asarray(x)
        if arr.dtype == object or arr.dtype.kind not in "iuf":
            arr = np.asarray(x, dtype=np.float64)
        arr = np.asarray(arr, dtype=np.float64)
    except Exception:
        return None
    if arr.shape != shape or not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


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
    Q = _real_matrix(qr["Q"], (n, k))
    R = _real_matrix(qr["R"], (k, m))
    if Q is None or R is None:
        return False
    if n == 0 or m == 0:
        return True

    if np.max(np.abs(Q.T @ Q - np.eye(k))) > ORTH_TOL * max(1.0, np.sqrt(k) / 10.0):
        return False
    r_scale = max(float(np.max(np.abs(R))), 1e-300)
    if np.max(np.abs(np.tril(R, -1)), initial=0.0) > TRI_RTOL * r_scale:
        return False
    a_norm = float(np.linalg.norm(A))
    err = float(np.linalg.norm(Q @ R - A))
    if not np.isfinite(err) or err > RECON_RTOL * a_norm + 1e-300:
        return False
    err2 = float(np.linalg.norm(Q @ np.triu(R) - A))
    if not np.isfinite(err2) or err2 > RECON_RTOL * a_norm + 1e-300:
        return False
    return True
