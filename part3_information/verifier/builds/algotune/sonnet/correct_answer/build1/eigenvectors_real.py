"""Validator for eigenvectors_real.

solution = (eigenvalues, eigenvectors).  Accepted iff
  * eigenvalues: n finite real numbers in descending order,
  * eigenvectors: an n x n array that is orthonormal and satisfies A v_i = lambda_i v_i (small relative residual).
The eigenvectors may be given as the rows of the array (what the benchmark's reference returns: "an array of n
eigenvectors") or as its columns (the layout of the example in the task description); either consistent
interpretation is accepted.  Eigenvectors in degenerate eigenspaces may be any orthonormal basis.
"""
import numpy as np

_TOL = 1e-8


def _real(x):
    a = np.asarray(x)
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            raise ValueError("complex")
        a = a.real
    if a.dtype.kind not in "biuf":
        raise ValueError("bad dtype")
    return a.astype(float)


def _is_solution(problem, solution):
    try:
        A = _real(problem)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        w = _real(solution[0])
        E = _real(solution[1])
        if w.shape != (n,) or E.shape != (n, n):
            return False
        if not (np.all(np.isfinite(w)) and np.all(np.isfinite(E))):
            return False
        nA = np.linalg.norm(A)
        scale = max(nA, 1e-300)
        if n > 1 and np.any(w[:-1] < w[1:] - _TOL * scale):      # descending order
            return False
        for V in (E.T, E):                                       # V[:, i] = i-th eigenvector
            if np.max(np.abs(V.T @ V - np.eye(n))) > _TOL:
                continue
            res = np.linalg.norm(A @ V - V * w[None, :])
            if res <= _TOL * scale:
                return True
        return False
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
