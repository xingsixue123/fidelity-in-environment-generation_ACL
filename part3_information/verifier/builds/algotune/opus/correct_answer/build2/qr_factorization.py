"""Validator for the qr_factorization task.

A (n x m, here m = n+1) must equal Q @ R with Q (n x n) having orthonormal columns and R (n x m) upper
triangular. Column signs of Q / row signs of R are free (QR is unique only up to these signs).
"""
import numbers

import numpy as np

_ORTHO_TOL = 1e-8     # max |Q^T Q - I| entry
_TRI_TOL = 1e-12      # entries of R below the diagonal, relative to max |R|
_RECON_TOL = 1e-8     # ||Q R - A||_F / ||A||_F


def _as_real_array(x):
    """Finite float64 ndarray built from purely numeric (non-string) data, else None."""
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "biuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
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
    Q = _as_real_array(qr["Q"])
    R = _as_real_array(qr["R"])
    if Q is None or R is None:
        return False
    if Q.shape != (n, k) or R.shape != (k, m):
        return False
    if n == 0 or m == 0:
        return True

    if np.max(np.abs(Q.T @ Q - np.eye(k))) > _ORTHO_TOL:
        return False
    rscale = max(float(np.max(np.abs(R))), np.finfo(float).tiny)
    if np.max(np.abs(np.tril(R, -1)), initial=0.0) > _TRI_TOL * rscale:
        return False
    normA = np.linalg.norm(A)
    res = np.linalg.norm(Q @ np.triu(R) - A)
    if normA == 0.0:
        return bool(res == 0.0)
    return bool(res <= _RECON_TOL * normA)
