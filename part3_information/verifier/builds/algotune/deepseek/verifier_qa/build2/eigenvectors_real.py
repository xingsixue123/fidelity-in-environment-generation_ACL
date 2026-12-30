"""Validator for the eigenvectors_real task."""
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
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0:
            return False
        if not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        ev_raw, V_raw = solution
        if not _is_seq(ev_raw) or not _is_seq(V_raw):
            return False
        ev = _numeric_array(ev_raw)
        V = _numeric_array(V_raw)
        if ev is None or V is None:
            return False
        if ev.ndim != 1 or ev.shape[0] != n:
            return False
        if V.ndim != 2 or V.shape != (n, n):
            return False
        if not np.all(np.isfinite(ev)) or not np.all(np.isfinite(V)):
            return False

        # Rows of V are the eigenvectors.  Unit norm and orthogonality.
        gram = V @ V.T
        if np.max(np.abs(gram - np.eye(n))) > 1e-6:
            return False

        # Eigen-equation residual, scaled by ||A||_F.
        scale = float(np.linalg.norm(A, ord='fro'))
        for i in range(n):
            res = np.linalg.norm(A @ V[i] - ev[i] * V[i])
            if not (res <= 1e-6 * (scale + 1e-12)):
                return False

        # Descending eigenvalues (ties in any order are fine).
        order_tol = 1e-8 * max(1.0, float(np.max(np.abs(ev))))
        for i in range(n - 1):
            if ev[i] < ev[i + 1] - order_tol:
                return False
        return True
    except Exception:
        return False
