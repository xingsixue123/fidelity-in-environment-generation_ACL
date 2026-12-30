"""Validator for the qr_factorization task.

Solution: {"QR": {"Q": Q, "R": R}} with A = Q @ R, Q with orthonormal columns, R upper triangular.
For A of shape (m, k) the reduced shapes are Q: (m, min(m,k)), R: (min(m,k), k); the complete shapes
Q: (m, m), R: (m, k) are accepted as well (identical for the n x (n+1) matrices of this task).
"""
import numbers

import numpy as np

RESIDUAL_RTOL = 1e-7    # ||Q R - A||_F <= RESIDUAL_RTOL * ||A||_F
ORTHO_TOL = 1e-7        # ||Q^T Q - I||_F <= ORTHO_TOL * sqrt(r)
STRUCT_RTOL = 1e-7      # ||tril(R, -1)||_F <= STRUCT_RTOL * ||A||_F


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _check(problem, solution):
    A = _real_array(problem["matrix"])
    if A is None or A.ndim != 2:
        return False
    m, k = A.shape
    if not isinstance(solution, dict) or "QR" not in solution:
        return False
    qr = solution["QR"]
    if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
        return False
    Q = _real_array(qr["Q"])
    R = _real_array(qr["R"])
    if Q is None or R is None or Q.ndim != 2 or R.ndim != 2:
        return False
    r = Q.shape[1]
    if Q.shape[0] != m or r not in (min(m, k), m) or R.shape != (r, k):
        return False
    if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
        return False
    if m == 0 or k == 0:
        return True

    normA = float(np.linalg.norm(A))

    # orthonormal columns
    G = Q.T @ Q
    G[np.diag_indices(r)] -= 1.0
    if not (np.linalg.norm(G) <= ORTHO_TOL * np.sqrt(r)):
        return False

    # upper triangular R
    if not (np.linalg.norm(np.tril(R, -1)) <= STRUCT_RTOL * max(normA, float(np.linalg.norm(R)))):
        return False

    # A = Q R
    if not (np.linalg.norm(Q @ R - A) <= RESIDUAL_RTOL * normA):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
