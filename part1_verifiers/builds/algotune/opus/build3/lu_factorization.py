"""Validator for the lu_factorization task.

Accepted: {"LU": {"P": P, "L": L, "U": U}} with n x n finite real matrices such that
  * P is a permutation matrix (entries 0/1, one 1 per row and column),
  * L is lower triangular with unit diagonal, U is upper triangular,
  * A = P @ L @ U up to a small backward error.
Any valid pivoting (not only scipy's) is accepted; the convention is A = P L U as stated in the task.
"""
import numpy as np

TRI_TOL = 1e-12      # entries that must be zero: |x| <= TRI_TOL * max(1, max|matrix|)
DIAG_TOL = 1e-12     # |L_ii - 1|
REC_TOL = 1e-9       # ||P L U - A||_F <= REC_TOL * ||A||_F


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
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "LU" not in solution:
        return False
    lu = solution["LU"]
    if not isinstance(lu, dict) or not all(k in lu for k in ("P", "L", "U")):
        return False
    P = _real_array(lu["P"])
    L = _real_array(lu["L"])
    U = _real_array(lu["U"])
    for M in (P, L, U):
        if M is None or M.shape != (n, n):
            return False
    if n == 0:
        return True

    # P: permutation matrix
    Pr = np.round(P)
    if np.max(np.abs(P - Pr)) > 1e-12:
        return False
    if np.any((Pr != 0) & (Pr != 1)):
        return False
    if np.any(Pr.sum(axis=0) != 1) or np.any(Pr.sum(axis=1) != 1):
        return False

    # L: unit lower triangular
    tl = TRI_TOL * max(1.0, float(np.max(np.abs(L))))
    if np.max(np.abs(np.triu(L, 1))) > tl:
        return False
    if np.max(np.abs(np.diag(L) - 1.0)) > DIAG_TOL:
        return False
    # U: upper triangular
    tu = TRI_TOL * max(1.0, float(np.max(np.abs(U))))
    if n > 1 and np.max(np.abs(np.tril(U, -1))) > tu:
        return False

    # reconstruction
    normA = float(np.linalg.norm(A))
    rows = np.argmax(Pr, axis=1)          # (P X)[i] = X[rows[i]]
    R = (L @ U)[rows] - A
    err = float(np.linalg.norm(R))
    if not np.isfinite(err):
        return False
    if err > REC_TOL * max(normA, 1e-300):
        return False
    return True
