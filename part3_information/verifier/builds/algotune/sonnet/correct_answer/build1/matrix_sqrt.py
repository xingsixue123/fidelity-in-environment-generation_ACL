"""Validator for matrix_sqrt.

solution = {"sqrtm": {"X": X}} where X must be the *principal* square root of A:
  * X @ X = A  (relative Frobenius residual <= 1e-8), and
  * every eigenvalue of X has non-negative real part (tolerance 1e-7 * spectral radius) -- this selects the
    principal root among the many non-principal square roots (an answer with X@X = A but an eigenvalue in the
    open left half plane is rejected, the task asks for the principal root).
Entries may be Python/NumPy complex numbers, real numbers or strings such as "1+2j".
"""
import numpy as np

_RES_TOL = 1e-8
_RE_TOL = 1e-7


def _complex_matrix(x):
    a = np.asarray(x)
    if a.dtype.kind in "biufc":
        out = a.astype(complex)
    elif a.dtype.kind in "US" or a.dtype == object:
        flat = [complex(str(v).replace(" ", "")) if isinstance(v, (str, bytes)) else complex(v) for v in a.ravel().tolist()]
        out = np.array(flat, dtype=complex).reshape(a.shape)
    else:
        raise ValueError("bad dtype")
    if out.ndim != 2 or not np.all(np.isfinite(out)):
        raise ValueError("bad matrix")
    return out


def _is_solution(problem, solution):
    try:
        A = _complex_matrix(problem["matrix"])
        n = A.shape[0]
        if A.shape != (n, n):
            return False
        if not isinstance(solution, dict) or not isinstance(solution.get("sqrtm"), dict) or "X" not in solution["sqrtm"]:
            return False
        X = _complex_matrix(solution["sqrtm"]["X"])
        if X.shape != (n, n):
            return False
        if np.linalg.norm(X @ X - A) > _RES_TOL * max(np.linalg.norm(A), 1e-300):
            return False
        ev = np.linalg.eigvals(X)
        rho = max(1.0, float(np.max(np.abs(ev)))) if n else 1.0
        if n and np.min(ev.real) < -_RE_TOL * rho:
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
