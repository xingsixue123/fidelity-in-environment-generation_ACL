import numpy as np
import contextlib

try:
    from threadpoolctl import threadpool_limits as _threadpool_limits
except Exception:  # threadpoolctl is optional
    _threadpool_limits = None


def _single_thread():
    """Run dense linear algebra single-threaded (multi-threaded LAPACK can be pathologically slow for small sizes)."""
    if _threadpool_limits is None:
        return contextlib.nullcontext()
    try:
        return _threadpool_limits(limits=1)
    except Exception:
        return contextlib.nullcontext()



def _real_array(x):
    """Convert to a float64 ndarray; reject complex / bool / strings / ragged / non-numeric input."""
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":
        raise ValueError("non-real numeric array expected")
    return a.astype(np.float64)


def is_solution(problem, solution) -> bool:
    try:
        A = _real_array(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not np.all(np.isfinite(A)):
            return False

        if isinstance(solution, dict) or not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        lam = _real_array(solution[0])
        V = _real_array(solution[1])
        if lam.shape != (n,) or V.shape != (n, n):
            return False
        if not (np.all(np.isfinite(lam)) and np.all(np.isfinite(V))):
            return False

        with _single_thread():
            norm_A = float(np.linalg.norm(A, 2)) if n > 0 else 0.0
        scale = max(1.0, norm_A)
        tol = 1e-7

        # eigenvalues sorted in descending order
        if n > 1 and np.any(lam[:-1] < lam[1:] - 1e-10 * scale):
            return False

        # eigenvalues agree with the true spectrum (descending)
        with _single_thread():
            ref = np.linalg.eigvalsh((A + A.T) / 2.0)[::-1]
        if np.max(np.abs(lam - ref)) > tol * scale:
            return False

        # row i of V is the eigenvector belonging to lam[i]: unit length and mutually orthogonal
        G = V @ V.T
        if np.max(np.abs(G - np.eye(n))) > tol:
            return False

        # A v_i = lam_i v_i
        R = V @ A.T - lam[:, None] * V  # row i = (A v_i - lam_i v_i)^T  (A symmetric)
        res = np.max(np.linalg.norm(R, axis=1))
        if res > tol * scale:
            return False
        return True
    except Exception:
        return False
