"""Validator for lu_factorization.

solution = {"LU": {"P", "L", "U"}} with P a permutation matrix, L lower triangular with unit diagonal, U upper
triangular and A = P L U (relative Frobenius residual <= 1e-8).  Any valid pivoting is accepted (the factorization
is not unique); the triangular structure is checked, not assumed.
"""
import numpy as np

_TOL = 1e-8


def _mat(x, shape=None):
    a = np.asarray(x)
    if a.dtype.kind not in "biuf":
        raise ValueError("bad dtype")
    a = a.astype(float)
    if shape is not None and a.shape != shape:
        raise ValueError("bad shape")
    if not np.all(np.isfinite(a)):
        raise ValueError("non finite")
    return a


def _is_solution(problem, solution):
    try:
        A = _mat(problem["matrix"])
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or not isinstance(solution.get("LU"), dict):
            return False
        lu = solution["LU"]
        P = _mat(lu["P"], (n, n))
        L = _mat(lu["L"], (n, n))
        U = _mat(lu["U"], (n, n))
        # permutation matrix
        Pr = np.rint(P)
        if np.max(np.abs(P - Pr)) > 1e-9 or np.any((Pr != 0) & (Pr != 1)):
            return False
        if np.any(Pr.sum(axis=0) != 1) or np.any(Pr.sum(axis=1) != 1):
            return False
        # triangular structure
        sL = max(1.0, np.max(np.abs(L)) if n else 1.0)
        sU = max(1.0, np.max(np.abs(U)) if n else 1.0)
        if np.max(np.abs(np.triu(L, 1)), initial=0.0) > 1e-10 * sL:
            return False
        if np.max(np.abs(np.diag(L) - 1.0), initial=0.0) > 1e-10:
            return False
        if np.max(np.abs(np.tril(U, -1)), initial=0.0) > 1e-10 * sU:
            return False
        R = Pr @ L @ U - A
        return bool(np.linalg.norm(R) <= _TOL * max(np.linalg.norm(A), 1e-300))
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
