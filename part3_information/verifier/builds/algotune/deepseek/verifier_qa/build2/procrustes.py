"""Validator for the orthogonal Procrustes task."""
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
        if not isinstance(problem, dict) or 'A' not in problem or 'B' not in problem:
            return False
        A = np.asarray(problem['A'], dtype=float)
        B = np.asarray(problem['B'], dtype=float)
        if A.ndim != 2 or B.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        if not (np.all(np.isfinite(A)) and np.all(np.isfinite(B))):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'solution' not in solution:
            return False
        G_raw = solution['solution']
        if not _is_seq(G_raw):
            return False
        G = _numeric_array(G_raw)
        if G is None or G.ndim != 2 or G.shape != (n, n) or not np.all(np.isfinite(G)):
            return False
        try:
            M = B @ A.T
            U, _, Vt = np.linalg.svd(M)
            Gref = U @ Vt
        except Exception:
            return False
        if not np.allclose(G, Gref, rtol=1e-5, atol=1e-5):
            return False
        if not np.allclose(G @ G.T, np.eye(n), rtol=1e-5, atol=1e-5):
            return False
        return True
    except Exception:
        return False
