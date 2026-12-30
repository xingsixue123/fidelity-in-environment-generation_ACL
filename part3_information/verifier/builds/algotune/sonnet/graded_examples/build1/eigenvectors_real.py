"""Validator for the real-symmetric eigenproblem task."""
import numpy as np


def _real_array(v):
    """Numeric ndarray of float64 (complex accepted only if imag part is exactly 0) or None."""
    if v is None or isinstance(v, (str, bytes, dict, set)):
        return None
    a = np.asarray(v)
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            return None
        a = a.real
    if a.dtype.kind not in "iuf":      # rejects bool/object/str
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if n == 0:
            return False
        if isinstance(solution, (str, bytes, dict, set)) or solution is None:
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        w = _real_array(solution[0])
        V = _real_array(solution[1])     # row i = i-th eigenvector
        if w is None or V is None or w.shape != (n,) or V.shape != (n, n):
            return False

        wref = np.linalg.eigvalsh((A + A.T) / 2.0)[::-1]       # descending
        scale = float(np.max(np.abs(wref)))
        if not scale > 0.0:
            scale = 1.0
        tol = 1e-6 * scale

        # sorted in descending order
        if np.any(np.diff(w) > 1e-12 * scale):
            return False
        # eigenvalues are the true eigenvalues
        if np.max(np.abs(w - wref)) > tol:
            return False
        # orthonormal set of eigenvectors
        G = V @ V.T
        if np.max(np.abs(G - np.eye(n))) > 1e-6:
            return False
        # A v_i = w_i v_i for every row i
        R = V @ A.T - w[:, None] * V          # row i: (A v_i - w_i v_i)^T   (A symmetric)
        res = np.sqrt(np.sum(R * R, axis=1))
        if np.max(res) > tol:
            return False
        return True
    except Exception:
        return False
