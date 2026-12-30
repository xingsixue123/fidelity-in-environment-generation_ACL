"""Validator for qr_factorization.

solution = {"QR": {"Q", "R"}} with Q having orthonormal columns (Q^T Q = I, max abs deviation <= 1e-8),
R upper triangular and A = Q R (relative Frobenius residual <= 1e-8).  Q is n x p with p = min(n, m) ("reduced",
what the reference returns) or p = n ("complete"); R is p x m.  No sign convention is imposed on diag(R).
"""
import numpy as np

_TOL = 1e-8


def _mat(x):
    a = np.asarray(x)
    if a.dtype.kind not in "biuf" or a.ndim != 2:
        raise ValueError("bad matrix")
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        raise ValueError("non finite")
    return a


def _is_solution(problem, solution):
    try:
        A = _mat(problem["matrix"])
        n, m = A.shape
        if not isinstance(solution, dict) or not isinstance(solution.get("QR"), dict):
            return False
        Q = _mat(solution["QR"]["Q"])
        R = _mat(solution["QR"]["R"])
        p = Q.shape[1]
        if Q.shape[0] != n or p not in (min(n, m), n) or R.shape != (p, m):
            return False
        if np.max(np.abs(Q.T @ Q - np.eye(p))) > _TOL:
            return False
        nA = max(np.linalg.norm(A), 1e-300)
        if np.max(np.abs(np.tril(R, -1)), initial=0.0) > 1e-10 * max(1.0, np.max(np.abs(R))):
            return False
        return bool(np.linalg.norm(Q @ R - A) <= _TOL * nA)
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
