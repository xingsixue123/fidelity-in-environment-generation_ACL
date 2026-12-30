"""Validator for psd_cone_projection: X must equal the Frobenius-norm projection of (the symmetric part of) A
onto the PSD cone (unique), be symmetric and PSD."""
import numpy as np


def _real_matrix(x):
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


def is_solution(problem, solution):
    try:
        A = np.asarray(problem['A'], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'X' not in solution:
            return False
        X = _real_matrix(solution['X'])
        if X.shape != (n, n):
            return False
        As = (A + A.T) / 2.0
        w, V = np.linalg.eigh(As)
        Xref = (V * np.maximum(w, 0.0)) @ V.T
        scale = max(np.linalg.norm(As), 1.0)
        # symmetric
        if np.linalg.norm(X - X.T) > 1e-8 * scale:
            return False
        Xs = (X + X.T) / 2.0
        # PSD (up to round-off)
        lam = np.linalg.eigvalsh(Xs)
        if lam.min(initial=0.0) < -1e-8 * scale:
            return False
        # equals the (unique) projection
        if np.linalg.norm(Xs - Xref) > 1e-8 * scale:
            return False
        return True
    except Exception:
        return False
