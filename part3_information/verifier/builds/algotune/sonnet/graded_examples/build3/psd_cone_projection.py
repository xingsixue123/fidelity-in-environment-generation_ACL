import contextlib
import numpy as np

try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None

_SYM_TOL = 1e-6      # |X - X^T| <= _SYM_TOL * max(1, max|X|)
_PSD_TOL = 1e-6      # lambda_min(sym(X)) >= -_PSD_TOL * max(1, ||X||_2)
_CLOSE = 5e-7        # ||X - X*||_F <= _CLOSE * max(1, ||X*||_F): X* is the unique minimiser


def _single_thread():
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        Xr = np.asarray(solution["X"])
        if Xr.dtype.kind not in "iuf" or Xr.shape != (n, n):
            return False
        X = Xr.astype(np.float64)
        if not np.all(np.isfinite(X)):
            return False

        with _single_thread():
            # the exact (unique) projection onto the PSD cone: X* = sum max(lambda_i, 0) u_i u_i^T
            w, U = np.linalg.eigh(0.5 * (A + A.T))
            Xs = (U * np.maximum(w, 0.0)) @ U.T

            # feasibility: symmetric and positive semidefinite (up to a tiny tolerance)
            if np.max(np.abs(X - X.T)) > _SYM_TOL * max(1.0, float(np.max(np.abs(X)))):
                return False
            ev = np.linalg.eigvalsh(0.5 * (X + X.T))
            if ev[0] < -_PSD_TOL * max(1.0, float(max(abs(ev[0]), abs(ev[-1])))):
                return False

        # optimality: the projection is unique, so X must coincide with it up to a small relative error
        return bool(np.linalg.norm(X - Xs) <= _CLOSE * max(1.0, float(np.linalg.norm(Xs))))
    except Exception:
        return False
