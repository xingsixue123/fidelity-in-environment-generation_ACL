"""Validator for eigenvectors_real.

solution = (eigenvalues, eigenvectors): eigenvalues (n,) descending, eigenvectors an (n, n) array whose ROW i is the
unit eigenvector belonging to eigenvalue i (this is what the reference returns; the description's example is
column-oriented but contradicts "an array of n eigenvectors" and the reference, see DECISIONS.md).
Checks: residual ||A v_i - lam_i v_i|| small, rows orthonormal, eigenvalues sorted descending.
By Weyl's inequality n orthonormal approximate eigenpairs with small residuals give the whole spectrum of A.
"""
import numpy as np

_TOL = 1e-8


def _real_array(x, ndim):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USV":
        raise ValueError
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            raise ValueError
        a = a.real
    a = a.astype(float)
    if a.ndim != ndim or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _check(problem, solution):
    A = np.asarray(problem, dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    if isinstance(solution, (dict, str, bytes)) or solution is None:
        return False
    if len(solution) != 2:
        return False
    lam = _real_array(solution[0], 1)
    V = _real_array(solution[1], 2)
    if lam.shape != (n,) or V.shape != (n, n):
        return False
    scale = max(1.0, float(np.max(np.abs(lam))) if n else 1.0)
    # sorted in descending order (allow rounding-level swaps of (near) equal eigenvalues)
    if n > 1 and np.any(np.diff(lam) > 1e-10 * scale):
        return False
    # orthonormal rows
    G = V @ V.T
    if np.max(np.abs(G - np.eye(n))) > _TOL:
        return False
    # residuals: A v_i = lam_i v_i  (v_i = V[i])
    R = V @ A.T - lam[:, None] * V       # row i: (A v_i)^T - lam_i v_i^T  (A symmetric or not, use A v)
    res = np.linalg.norm(R, axis=1)
    if np.max(res) > _TOL * scale:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):  # multi-threaded BLAS/LAPACK is pathologically slow for these sizes
            return bool(_check(problem, solution))
    except Exception:
        return False
