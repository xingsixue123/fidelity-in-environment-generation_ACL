"""Validator for eigenvectors_real.

Accepts (eigenvalues, eigenvectors) where eigenvalues are sorted descending and the eigenvectors form an
orthonormal eigenbasis of the symmetric input matrix.  The description says "list of eigenvectors" (rows, as the
reference returns them) while its example shows them as columns, so either orientation is accepted (one orientation
for the whole answer).
"""
import numpy as np


def _real_array(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US':
            return None
        if a.dtype.kind == 'O':
            a = np.array(x, dtype=np.float64)
        if a.dtype.kind == 'c':
            if np.any(a.imag != 0):
                return None
            a = a.real
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _check(A, w, V, scale):
    """V: columns are the eigenvectors."""
    n = A.shape[0]
    # orthonormal columns
    G = V.T @ V
    if np.max(np.abs(G - np.eye(n))) > 1e-8:
        return False
    # A V = V diag(w)
    R = A @ V - V * w[None, :]
    if np.linalg.norm(R) > 1e-8 * max(1.0, scale) * max(1.0, np.sqrt(n)):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        A = _real_array(problem)
        if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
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
        # eigenvalues must be the spectrum of A (spectral norm = max |eigenvalue|)
        w_ref = np.linalg.eigvalsh((A + A.T) / 2.0)[::-1]
        scale = float(np.max(np.abs(w_ref)))
        # descending order (allow rounding-level ties)
        if n > 1 and np.any(np.diff(w) > 1e-9 * max(1.0, scale)):
            return False
        if np.max(np.abs(w - w_ref)) > 1e-8 * max(1.0, scale):
            return False
        # rows-as-eigenvectors (as in the reference) or columns-as-eigenvectors (as in the example)
        if _check(A, w, V.T, scale):
            return True
        if _check(A, w, V, scale):
            return True
        return False
    except Exception:
        return False
