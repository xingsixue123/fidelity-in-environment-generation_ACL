"""Validator for psd_cone_projection: X must be the (unique) Euclidean projection of the symmetric A onto the PSD cone."""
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


def is_solution(problem, solution) -> bool:
    try:
        A = _real_array(problem['A'])
        if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'X' not in solution:
            return False
        X = _real_array(solution['X'])
        if X is None or X.shape != (n, n):
            return False
        if n == 0:
            return True
        As = 0.5 * (A + A.T)
        w, V = np.linalg.eigh(As)
        Xref = (V * np.maximum(w, 0.0)) @ V.T
        nA = max(1.0, float(np.linalg.norm(As)))
        # symmetric
        if np.max(np.abs(X - X.T)) > 1e-7 * nA:
            return False
        Xs = 0.5 * (X + X.T)
        # equal to the projection (unique minimiser of ||A - X||_F over the PSD cone).  Since the projection is PSD,
        # lambda_min(X) >= -||X - Xref||_2 >= -1e-6 ||A||_F, i.e. X is PSD up to the same tolerance.
        if np.linalg.norm(Xs - Xref) > 1e-6 * nA:
            return False
        return True
    except Exception:
        return False
