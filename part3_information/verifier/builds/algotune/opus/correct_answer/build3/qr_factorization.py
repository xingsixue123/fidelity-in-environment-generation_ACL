"""Validator for the qr_factorization task.

A (n x m) = Q R with Q having orthonormal columns and R upper triangular.
The reduced factorization is expected: Q is n x min(n, m), R is min(n, m) x m
(for the generated n x (n+1) matrices: Q n x n, R n x (n+1)). Any sign convention is
accepted.
"""
import numpy as np


def _real_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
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
    Q = _real_matrix(qr["Q"], (n, k))
    R = _real_matrix(qr["R"], (k, m))
    if Q is None or R is None:
        return False
    if n == 0 or m == 0:
        return True

    # Orthonormal columns.
    G = Q.T @ Q
    if np.max(np.abs(G - np.eye(k))) > 1e-9:
        return False

    # Upper triangular R (entries strictly below the diagonal must vanish).
    normA = np.linalg.norm(A)
    if k > 1:
        low = np.tril(R, -1)
        if np.max(np.abs(low)) > 1e-12 * max(normA, 1e-300):
            return False
    Rc = np.triu(R)

    # Reconstruction.
    err = np.linalg.norm(Q @ Rc - A)
    if not np.isfinite(err) or err > 1e-9 * max(normA, 1e-300):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
