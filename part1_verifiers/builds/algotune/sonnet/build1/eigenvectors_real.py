"""Validator for eigenvectors_real: (eigenvalues, eigenvectors) of a real symmetric matrix.
eigenvalues: n reals in descending order. eigenvectors: n orthonormal unit vectors.
The reference returns the eigenvectors as a list of n vectors (vector i belongs to eigenvalue i, i.e. the ROWS of
the returned array); the example of the description shows them as columns. Both layouts are accepted."""
import numpy as np


def _real_array(x):
    a = np.asarray(x)
    if a.dtype.kind == 'c':
        if np.any(a.imag != 0):
            raise ValueError('complex')
        a = a.real
    if a.dtype.kind not in 'fiu':
        raise ValueError('non numeric')
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        raise ValueError('non finite')
    return a


def _check_layout(A, lam, W, scale):
    """W[i] is the eigenvector belonging to lam[i]."""
    n = A.shape[0]
    tol = 1e-8 * scale
    # orthonormal
    if np.max(np.abs(W @ W.T - np.eye(n)), initial=0.0) > 1e-8:
        return False
    # A v_i = lam_i v_i
    R = A @ W.T - W.T * lam[None, :]
    if np.max(np.linalg.norm(R, axis=0), initial=0.0) > tol:
        return False
    return True


def is_solution(problem, solution):
    try:
        A = _real_array(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if isinstance(solution, dict) or not hasattr(solution, '__len__') or len(solution) != 2:
            return False
        lam = _real_array(solution[0])
        W = _real_array(solution[1])
        if lam.shape != (n,) or W.shape != (n, n):
            return False
        scale = max(np.max(np.abs(A), initial=0.0), 1.0) * max(1.0, np.sqrt(n))
        # descending order
        if n > 1 and np.any(np.diff(lam) > 1e-9 * scale):
            return False
        # eigenvalues must match the true ones
        true = np.sort(np.linalg.eigvalsh((A + A.T) / 2.0))[::-1]
        if np.max(np.abs(lam - true), initial=0.0) > 1e-8 * scale:
            return False
        if _check_layout(A, lam, W, scale):
            return True
        if _check_layout(A, lam, W.T, scale):
            return True
        return False
    except Exception:
        return False
