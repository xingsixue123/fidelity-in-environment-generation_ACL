import contextlib

import numpy as np

try:
    from threadpoolctl import threadpool_limits as _threadpool_limits
except Exception:  # threadpoolctl is optional
    _threadpool_limits = None


def _single_thread():
    if _threadpool_limits is None:
        return contextlib.nullcontext()
    try:
        return _threadpool_limits(limits=1)
    except Exception:
        return contextlib.nullcontext()


_SYM_TOL = 1e-8     # |X - X^T| relative to max(1, |X|_max)
_PSD_TOL = 1e-8     # smallest eigenvalue >= -_PSD_TOL * max(1, largest eigenvalue)
_CLOSE_RTOL = 1e-6  # ||X - X*||_F <= _CLOSE_RTOL * max(||X*||_F, 1)   (X* = the unique projection)


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        x = np.asarray(solution["X"])
        if x.dtype.kind not in "fiu":
            return False
        X = x.astype(float)
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False

        scale = max(1.0, float(np.max(np.abs(X))) if n else 1.0)
        if n and np.max(np.abs(X - X.T)) > _SYM_TOL * scale:
            return False

        with _single_thread():
            w = np.linalg.eigvalsh(0.5 * (X + X.T))
            if n and w.min() < -_PSD_TOL * max(1.0, float(w.max())):
                return False

            # the projection is unique: X* = sum max(lambda_i, 0) u_i u_i^T
            As = 0.5 * (A + A.T)
            lam, U = np.linalg.eigh(As)
            Xs = (U * np.maximum(lam, 0.0)) @ U.T
        err = float(np.linalg.norm(X - Xs))
        if err > _CLOSE_RTOL * max(float(np.linalg.norm(Xs)), 1.0):
            return False
        return True
    except Exception:
        return False
