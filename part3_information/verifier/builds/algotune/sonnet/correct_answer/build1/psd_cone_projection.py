"""Validator for psd_cone_projection.

The projection of a symmetric A onto the PSD cone is unique: X = sum max(lambda_i, 0) u_i u_i^T.  The reference is
recomputed with a symmetric eigendecomposition; the answer must be a finite n x n matrix with
||X - X_ref||_F <= 1e-8 * max(1, ||A||_F), be symmetric (tolerance 1e-8 relative) and positive semidefinite
(smallest eigenvalue >= -1e-8 * max(1, ||A||_F)).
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
        A = _mat(problem["A"])
        n = A.shape[0]
        if A.shape != (n, n):
            return False
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        X = _mat(solution["X"])
        if X.shape != (n, n):
            return False
        scale = max(1.0, np.linalg.norm(A))
        if np.linalg.norm(X - X.T) > _TOL * scale:
            return False
        As = 0.5 * (A + A.T)
        w, v = np.linalg.eigh(As)
        Xref = (v * np.maximum(w, 0.0)) @ v.T
        if np.linalg.norm(X - Xref) > _TOL * scale:
            return False
        if n and np.linalg.eigvalsh(0.5 * (X + X.T))[0] < -_TOL * scale:
            return False
        return True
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
