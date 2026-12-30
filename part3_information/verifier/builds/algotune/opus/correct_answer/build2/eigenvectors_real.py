"""Validator for the eigenvectors_real task.

A solution is a pair (eigenvalues, eigenvectors): eigenvalues sorted in descending order and
eigenvectors[i] the unit eigenvector belonging to eigenvalues[i]; the eigenvectors must be orthonormal.
"""
import numbers

import numpy as np

# Tolerances (relative to the spectral scale of A, i.e. max |eigenvalue|).
_ORTHO_TOL = 1e-8      # max |V V^T - I| entry
_RESID_TOL = 1e-8      # max_i ||A v_i - w_i v_i|| / ||A||_2
_EIGVAL_TOL = 1e-8     # max_i |w_i - lambda_i| / ||A||_2 (lambda sorted descending)
_ORDER_TOL = 1e-12     # allowed violation of the descending order, relative to ||A||_2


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
    A = np.asarray(problem, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    A = 0.5 * (A + A.T)

    if not isinstance(solution, (tuple, list)) or len(solution) != 2:
        return False
    w = _as_real_array(solution[0])
    V = _as_real_array(solution[1])
    if w is None or V is None:
        return False
    if w.shape != (n,) or V.shape != (n, n):
        return False
    if n == 0:
        return True

    lam = np.linalg.eigvalsh(A)[::-1]          # true eigenvalues, descending
    scale = max(float(np.max(np.abs(lam))), np.finfo(float).tiny)

    # eigenvalues sorted in descending order
    if np.any(np.diff(w) > _ORDER_TOL * scale):
        return False
    # eigenvalues equal the spectrum of A
    if np.max(np.abs(w - lam)) > _EIGVAL_TOL * scale:
        return False
    # rows of V are orthonormal (this includes unit length)
    if np.max(np.abs(V @ V.T - np.eye(n))) > _ORTHO_TOL:
        return False
    # each row is an eigenvector for its eigenvalue
    R = V @ A - w[:, None] * V                  # row i: (A v_i - w_i v_i)^T  (A symmetric)
    if np.max(np.linalg.norm(R, axis=1)) > _RESID_TOL * scale:
        return False
    return True
