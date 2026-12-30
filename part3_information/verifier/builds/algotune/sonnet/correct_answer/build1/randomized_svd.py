"""Validator for randomized_svd.

solution = {"U": n x k, "S": k, "V": m x k} with k = n_components, A ~= U diag(S) V^T.  Accepted iff
  * all arrays are finite real arrays of the stated shapes, U and V have orthonormal columns
    (max |U^T U - I|, max |V^T V - I| <= 1e-8) and S >= 0;
  * the reconstruction is essentially optimal: ||A - U diag(S) V^T||_F <= (1 + 1e-3) * ||A - A_k||_F
    + 1e-12 ||A||_F where A_k is the best rank-k approximation (truncated SVD).
The benchmark's reference (sklearn randomized_svd, n_iter=5) reaches ratio 1 + 1e-15 on these low-rank + noise
matrices; a sketch without power iterations is 15-40 % above the optimum, one power iteration ~1e-7, so the
threshold separates "converged" from "unconverged / sloppy" answers.  The order of the singular triplets is not
checked (the decomposition is what matters), V must be m x k (not transposed).
The optimal error comes from a full SVD when min(n, m) <= 400 and otherwise from a high-accuracy randomized SVD
(8 power iterations, 30 oversamples), whose error is an upper bound of the optimum.
"""
import numpy as np

_ORTH_TOL = 1e-8
_RATIO = 1e-3


def _mat(x):
    a = np.asarray(x)
    if a.dtype.kind not in "biuf":
        raise ValueError("bad dtype")
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        raise ValueError("non finite")
    return a


def _is_solution(problem, solution):
    try:
        A = _mat(problem["matrix"])
        k = int(problem["n_components"])
        if A.ndim != 2 or k < 1 or k > min(A.shape):
            return False
        n, m = A.shape
        if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
            return False
        U = _mat(solution["U"])
        S = _mat(solution["S"])
        V = _mat(solution["V"])
        if U.shape != (n, k) or V.shape != (m, k) or S.shape != (k,):
            return False
        if np.any(S < -1e-12):
            return False
        if np.max(np.abs(U.T @ U - np.eye(k))) > _ORTH_TOL or np.max(np.abs(V.T @ V - np.eye(k))) > _ORTH_TOL:
            return False
        nA = np.linalg.norm(A)
        err = np.linalg.norm(A - (U * S) @ V.T)
        if min(n, m) <= 400:
            s = np.linalg.svd(A, compute_uv=False)
            opt = float(np.sqrt(max(np.sum(s[k:] ** 2), 0.0)))
        else:
            from sklearn.utils.extmath import randomized_svd
            Ur, Sr, Vr = randomized_svd(A, n_components=k, n_iter=8, n_oversamples=30, random_state=0)
            opt = float(np.linalg.norm(A - (Ur * Sr) @ Vr))
        return bool(err <= (1.0 + _RATIO) * opt + 1e-12 * nA)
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
