"""Validator for eigenvectors_real.

Solution must be a pair (eigenvalues, eigenvectors): n finite real eigenvalues in descending order and an n x n
array whose ROWS are the corresponding eigenvectors.  Checks (relative to s = max(1, ||A||_2)):
  * rows orthonormal: max |V V^T - I| <= 1e-6
  * residuals: ||A v_i - lambda_i v_i||_2 <= 1e-6 * s for every i
  * eigenvalues match numpy.linalg.eigvalsh (descending) within 1e-6 * s
Any sign / any orthonormal basis of a repeated eigenspace is accepted.
"""
import numpy as np

_TOL = 1e-6


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype == object:
        return None
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            return None
        a = a.real
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem, dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, (tuple, list)) or len(solution) != 2:
        return False
    w = _real_array(solution[0])
    V = _real_array(solution[1])
    if w is None or V is None:
        return False
    if w.shape != (n,) or V.shape != (n, n):
        return False
    if n == 0:
        return True
    ref = np.linalg.eigvalsh(A)[::-1]
    s = max(1.0, float(np.max(np.abs(ref))))
    # descending order
    if np.any(np.diff(w) > _TOL * s * 1e-3):
        return False
    # eigenvalues
    if np.any(np.abs(w - ref) > _TOL * s):
        return False
    # orthonormality of rows
    G = V @ V.T
    if np.max(np.abs(G - np.eye(n))) > _TOL:
        return False
    # residuals  (rows are eigenvectors)
    R = A @ V.T - V.T * w[None, :]
    res = np.sqrt(np.sum(R * R, axis=0))
    if np.any(res > _TOL * s):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
