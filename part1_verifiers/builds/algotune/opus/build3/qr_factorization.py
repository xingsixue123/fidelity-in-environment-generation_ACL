"""Validator for the qr_factorization task.

Accepted: {"QR": {"Q": Q, "R": R}} with finite real matrices, A of shape (m, p), K = min(m, p) (reduced) or
K = m (complete), Q of shape (m, K), R of shape (K, p), such that
  * Q has orthonormal columns,
  * R is upper triangular,
  * A = Q @ R up to a small backward error.
Sign conventions of the factorisation are free (QR is not unique).
"""
import numpy as np

ORTH_TOL = 1e-8      # max |Q^T Q - I|
TRI_TOL = 1e-12      # |R_ij| (i > j) <= TRI_TOL * max(1, max|R|)
REC_TOL = 1e-9       # ||Q R - A||_F <= REC_TOL * ||A||_F


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.complex128)
    if a.dtype.kind == "c":
        if a.size and not np.all(np.abs(a.imag) <= 1e-12 * max(1.0, float(np.max(np.abs(a.real))))):
            return None
        a = a.real
    if a.dtype.kind not in "biuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    if A.ndim != 2:
        return False
    m, p = A.shape
    if not isinstance(solution, dict) or "QR" not in solution:
        return False
    qr = solution["QR"]
    if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
        return False
    Q = _real_array(qr["Q"])
    R = _real_array(qr["R"])
    if Q is None or R is None or Q.ndim != 2 or R.ndim != 2:
        return False
    K = Q.shape[1]
    if Q.shape[0] != m or K not in (min(m, p), m) or R.shape != (K, p):
        return False
    if m == 0 or p == 0:
        return True

    G = Q.T @ Q
    G[np.diag_indices(K)] -= 1.0
    if np.max(np.abs(G)) > ORTH_TOL:
        return False
    if K > 1:
        t = TRI_TOL * max(1.0, float(np.max(np.abs(R))))
        if np.max(np.abs(np.tril(R, -1))) > t:
            return False
    normA = float(np.linalg.norm(A))
    err = float(np.linalg.norm(Q @ R - A))
    if not np.isfinite(err) or err > REC_TOL * max(normA, 1e-300):
        return False
    return True
