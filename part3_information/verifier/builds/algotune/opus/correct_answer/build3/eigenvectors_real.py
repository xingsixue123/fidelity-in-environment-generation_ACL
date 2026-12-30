"""Validator for the eigenvectors_real task.

Solution: (eigenvalues, eigenvectors) with eigenvalues sorted descending and
eigenvectors[i] the unit eigenvector belonging to eigenvalues[i] (row layout, as in the
example and the reference). Eigenvectors are only defined up to sign (and up to a
rotation inside a repeated eigenvalue's eigenspace), so they are checked through
orthonormality and the eigen-residual, not by comparison with a reference.
"""
import numpy as np


def _real_array(x, shape):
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
    A = np.asarray(problem, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, (tuple, list)) or len(solution) != 2:
        return False
    w = _real_array(solution[0], (n,))
    V = _real_array(solution[1], (n, n))
    if w is None or V is None:
        return False
    if n == 0:
        return True
    As = 0.5 * (A + A.T)
    true_w = np.linalg.eigvalsh(As)[::-1]
    scale = max(np.max(np.abs(true_w)), 1e-300)
    tol = 1e-8 * scale

    # Sorted in descending order (ties up to rounding allowed).
    if n > 1 and np.any(np.diff(w) > 1e-12 * scale):
        return False
    # Eigenvalues match the spectrum (with multiplicity).
    if np.max(np.abs(w - true_w)) > tol:
        return False
    # Orthonormal set of eigenvectors.
    if np.max(np.abs(V @ V.T - np.eye(n))) > 1e-8:
        return False
    # Each row is an eigenvector for its eigenvalue.
    Res = As @ V.T - V.T * w[None, :]
    col_res = np.sqrt(np.sum(Res * Res, axis=0))
    if not np.all(np.isfinite(col_res)) or np.max(col_res) > tol:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
