"""Validator for the PCA task."""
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
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem['X'], dtype=float)
        r = int(problem['n_components'])
        if X.ndim != 2 or X.shape[0] == 0 or r < 0:
            return False
        if not np.all(np.isfinite(X)):
            return False
        if not _is_seq(solution):
            return False
        V = _numeric_array(solution)
        if V is None or V.ndim != 2 or V.shape != (r, X.shape[1]) or not np.all(np.isfinite(V)):
            return False

        # Rows must be orthonormal.
        if r > 0:
            gram = V @ V.T
            if not np.allclose(gram, np.eye(r), rtol=1e-4, atol=1e-5):
                return False

        Xc = X - X.mean(axis=0, keepdims=True)
        # The largest attainable projected energy for an orthonormal basis.
        try:
            s = np.linalg.svd(Xc, compute_uv=False)
        except Exception:
            return False
        s = np.asarray(s, dtype=float)
        p = min(r, s.size)
        best = float(np.sum(s[:p] ** 2))
        if r == 0:
            obj = 0.0
        else:
            obj = float(np.sum((Xc @ V.T) ** 2))
        tol = 1e-5 + 1e-4 * best
        return obj >= best - tol
    except Exception:
        return False
