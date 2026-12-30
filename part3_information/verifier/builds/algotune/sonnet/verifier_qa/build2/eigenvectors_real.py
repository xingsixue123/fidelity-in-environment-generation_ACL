"""Validator for the eigenvectors_real task (numpy only).

The solution is a pair (eigenvalues, eigenvectors); eigenvectors[i] (a ROW) is the unit eigenvector of eigenvalues[i];
eigenvalues must be in descending order.  No reference is needed: n orthonormal vectors with small residuals
A v = lambda v form a complete eigen-decomposition.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real(x):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.array(problem, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0 or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    if not (isinstance(solution, (list, tuple)) and len(solution) == 2):
        return False
    lam = _real(solution[0])
    V = _real(solution[1])
    if lam is None or V is None or lam.shape != (n,) or V.shape != (n, n):
        return False
    scale = max(np.linalg.norm(A, 'fro'), 1e-300)
    # descending order (non-increasing up to floating-point noise on equal eigenvalues)
    tol_sort = 1e-10 * max(1.0, float(np.max(np.abs(lam))))
    if np.any(np.diff(lam) > tol_sort):
        return False
    # unit norm + orthogonality of the rows
    G = V @ V.T
    if np.max(np.abs(G - np.eye(n))) > 1e-6:
        return False
    # residual of every eigenpair: A v_i = lambda_i v_i  (v_i is row i)
    R = A @ V.T - V.T * lam[None, :]
    res = np.sqrt(np.sum(R * R, axis=0))
    if np.max(res) / scale > 1e-6:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
