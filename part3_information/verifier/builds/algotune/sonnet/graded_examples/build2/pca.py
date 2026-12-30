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


_ORTH_TOL = 1e-6      # max |V V^T - I|
_ENERGY_RTOL = 1e-6   # allowed relative loss of ||(X - mean) V^T||_F^2 w.r.t. the optimum


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["n_components"])
        if X.ndim != 2 or not np.all(np.isfinite(X)) or k < 1:
            return False
        m, n = X.shape
        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        a = np.asarray(solution)
        if a.dtype.kind not in "fiu":
            return False
        V = a.astype(float)
        if V.shape != (k, n) or not np.all(np.isfinite(V)):
            return False
        if k > min(m, n):
            return False

        # (1) orthonormal rows
        G = V @ V.T
        if np.max(np.abs(G - np.eye(k))) > _ORTH_TOL:
            return False

        # (2) maximal explained variance of the centred data
        Xc = X - X.mean(axis=0)
        with _single_thread():
            s = np.linalg.svd(Xc, compute_uv=False)
        e_opt = float(np.sum(s[:k] ** 2))
        e_sol = float(np.sum((Xc @ V.T) ** 2))
        if e_sol < e_opt - _ENERGY_RTOL * max(e_opt, 1e-300):
            return False
        return True
    except Exception:
        return False
