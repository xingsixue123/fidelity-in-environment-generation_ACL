"""Validator for the eigenvectors_real task.

A solution is a pair (eigenvalues, eigenvectors):
  * eigenvalues: n real numbers sorted in descending order, equal to the eigenvalues of A;
  * eigenvectors: n vectors of length n (one per row, row i belongs to eigenvalue i) that are orthonormal and
    satisfy A v_i = lambda_i v_i.
Any sign / any orthonormal basis of a (numerically) repeated eigenspace is accepted.
"""
import numpy as np

RTOL = 1e-8  # relative to the spectral norm of A
ORTH_TOL = 1e-8


def _real_array(x, ndim):
    if isinstance(x, (str, bytes, dict, set)) or x is None:
        return None
    try:
        arr = np.asarray(x)
    except Exception:
        return None
    if arr.dtype == object or arr.dtype.kind not in "biufc" or arr.dtype.kind == "b":
        try:
            arr = np.asarray(x, dtype=np.float64)
        except Exception:
            return None
    if arr.ndim != ndim:
        return None
    if arr.dtype.kind == "c":
        if arr.size and np.max(np.abs(arr.imag)) > 1e-12 * max(1.0, float(np.max(np.abs(arr.real)))):
            return None
        arr = arr.real
    arr = np.asarray(arr, dtype=np.float64)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if isinstance(solution, dict):
        return False
    if not isinstance(solution, (tuple, list)) or len(solution) != 2:
        return False
    w = _real_array(solution[0], 1)
    V = _real_array(solution[1], 2)
    if w is None or V is None:
        return False
    if w.shape != (n,) or V.shape != (n, n):
        return False
    if n == 0:
        return True

    A = 0.5 * (A + A.T)
    w_ref = np.linalg.eigvalsh(A)[::-1]
    scale = max(float(np.max(np.abs(w_ref))), 1e-300)
    tol = RTOL * max(scale, 1e-12)

    # eigenvalues: sorted in descending order and equal to the true spectrum
    if np.any(w[1:] > w[:-1] + tol):
        return False
    if np.max(np.abs(w - w_ref)) > tol:
        return False

    # eigenvectors (rows): unit length and mutually orthogonal
    G = V @ V.T
    if np.max(np.abs(G - np.eye(n))) > ORTH_TOL * max(1.0, np.sqrt(n) / 10.0):
        return False

    # eigen-equation A v_i = w_i v_i for every row
    R = V @ A - w[:, None] * V  # row i: (A v_i)^T - w_i v_i^T (A symmetric)
    if np.max(np.linalg.norm(R, axis=1)) > tol * max(1.0, np.sqrt(n) / 10.0):
        return False
    return True
