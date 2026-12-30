"""Validator for pca.

solution = V, an (n_components x n_features) array.  Accepted iff
  * V is finite, has the right shape and orthonormal rows (max |V V^T - I| <= 1e-8),
  * it maximises the captured variance: ||(X - mean) V^T||_F^2 >= (1 - 1e-8) * (sum of the n_components largest
    squared singular values of the centred data), i.e. the optimum of the task's objective, and
  * whenever the optimal subspace is well defined (gap sigma_k^2 - sigma_{k+1}^2 >= 1e-6 * sigma_1^2) the row
    space of V equals it: the sine of the largest principal angle to the exact top-k right-singular subspace is
    <= 1e-6.  (This is needed because on low-rank-plus-noise data the *objective* is almost flat: skipping the
    centering or using an unconverged randomized SVD changes it by only 1e-7..1e-10 while the subspace is off by
    1e-3..1e-4; reference-quality answers are within 1e-8 or better.)
Any orthonormal basis of the optimal subspace is accepted (signs / order / rotations within the subspace are free).
"""
import numpy as np

_ORTH_TOL = 1e-8
_OBJ_TOL = 1e-8
_SIN_TOL = 1e-6
_GAP_MIN = 1e-6


def _is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["n_components"])
        if X.ndim != 2 or not np.all(np.isfinite(X)) or k < 1:
            return False
        m, d = X.shape
        if k > min(m, d):
            return False
        V = np.asarray(solution)
        if V.dtype.kind not in "biuf" or V.shape != (k, d):
            return False
        V = V.astype(float)
        if not np.all(np.isfinite(V)):
            return False
        if np.max(np.abs(V @ V.T - np.eye(k))) > _ORTH_TOL:
            return False
        Xc = X - X.mean(axis=0)
        _, S, Vt = np.linalg.svd(Xc, full_matrices=False)
        s2 = S ** 2
        opt = float(np.sum(s2[:k]))
        val = float(np.sum((Xc @ V.T) ** 2))
        if not val >= (1.0 - _OBJ_TOL) * opt - 1e-300:
            return False
        nxt = s2[k] if k < len(s2) else 0.0
        if s2[0] > 0 and (s2[k - 1] - nxt) >= _GAP_MIN * s2[0]:
            E = Vt[:k].T                                  # d x k, exact top-k right singular subspace
            R = V.T - E @ (E.T @ V.T)
            if np.linalg.norm(R, 2) > _SIN_TOL:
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
