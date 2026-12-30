"""Validator for procrustes (minimize ||G A - B||_F over orthogonal G).

solution = {"solution": G}.  G must be a finite n x n orthogonal matrix (max |G^T G - I| <= 1e-8) whose objective
||G A - B||_F^2 is within 1e-11 * (||A||_F^2 + ||B||_F^2) (plus a tiny absolute floor) of the optimum, which is
computed from the SVD of B A^T (G* = U V^T).  Because the optimum may be non-unique, the objective (not G itself)
is compared.
"""
import numpy as np

_ORTH_TOL = 1e-8
_OBJ_TOL = 1e-11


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
        B = _mat(problem["B"])
        if A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        G = _mat(solution["solution"])
        if G.shape != (n, n):
            return False
        if np.max(np.abs(G.T @ G - np.eye(n))) > _ORTH_TOL or np.max(np.abs(G @ G.T - np.eye(n))) > _ORTH_TOL:
            return False
        U, _, Vt = np.linalg.svd(B @ A.T)
        Gs = U @ Vt
        f_opt = np.linalg.norm(Gs @ A - B) ** 2
        f = np.linalg.norm(G @ A - B) ** 2
        scale = np.linalg.norm(A) ** 2 + np.linalg.norm(B) ** 2
        return bool(f <= f_opt + _OBJ_TOL * scale + 1e-300)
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
