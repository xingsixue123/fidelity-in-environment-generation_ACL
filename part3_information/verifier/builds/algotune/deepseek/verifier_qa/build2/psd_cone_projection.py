"""Validator for the PSD cone projection task."""
import numpy as np


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or 'A' not in problem:
            return False
        A = np.asarray(problem['A'], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0:
            return False
        if not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'X' not in solution:
            return False
        X_raw = solution['X']
        if not _is_seq(X_raw):
            return False
        X = _numeric_array(X_raw)
        if X is None or X.ndim != 2 or X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False
        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-6):
            return False
        Xs = 0.5 * (X + X.T)
        try:
            eig = np.linalg.eigvalsh(Xs)
        except Exception:
            return False
        if np.min(eig) < -1e-5:
            return False

        # Optimal projection objective is the sum of squares of A's negative eigenvalues.
        try:
            lam = np.linalg.eigvalsh(A)
        except Exception:
            return False
        ref_obj = float(np.sum(np.minimum(lam, 0.0) ** 2))
        obj = float(np.sum((A - Xs) ** 2))
        return obj <= ref_obj * (1.0 + 1e-5) + 1e-8
    except Exception:
        return False
