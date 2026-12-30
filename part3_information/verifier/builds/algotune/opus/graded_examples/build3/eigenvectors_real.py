"""Validator for eigenvectors_real.

Accepted iff the answer is a pair (eigenvalues, eigenvectors) with n finite eigenvalues in descending order that
match the true spectrum, and n eigenvectors (rows) that are orthonormal and satisfy A v_i = lambda_i v_i.
All tolerances are relative to scale = max(1, ||A||_2).
"""
import numpy as np

_TOL = 1e-8


def _num_array(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, (tuple, list)) or len(solution) != 2:
        return False
    lam = _num_array(solution[0])
    V = _num_array(solution[1])
    if lam is None or V is None or lam.shape != (n,) or V.shape != (n, n):
        return False
    if n == 0:
        return True

    true = np.linalg.eigvalsh(A)[::-1]
    scale = max(1.0, float(np.max(np.abs(true))))
    tol = _TOL * scale

    # descending order
    if np.any(np.diff(lam) > 1e-12 * scale):
        return False
    # eigenvalues match the spectrum
    if np.max(np.abs(lam - true)) > tol:
        return False
    # orthonormal rows
    G = V @ V.T
    if np.max(np.abs(G - np.eye(n))) > _TOL:
        return False
    # eigen-equation A v_i = lambda_i v_i (rows of V)
    R = V @ A.T - lam[:, None] * V          # row i = (A v_i)^T - lambda_i v_i^T  (A symmetric)
    if np.max(np.linalg.norm(R, axis=1)) > tol:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
