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


_ORTH_TOL = 1e-4   # max |U^T U - I|, |V^T V - I|   (float32 solvers give ~2e-6)
# The reference is a randomized (approximate) SVD and the owner accepts speed-tuned approximations: the Frobenius
# error of a valid answer may exceed that of the optimal rank-k approximation by this fraction of ||A||_F.
_EXCESS_FRAC = 0.2
_S_CONSISTENCY = 0.02  # |s_i - u_i^T A v_i| <= 2% of the largest singular value


def _arr(x, shape):
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":
        raise ValueError("numeric array expected")
    a = a.astype(np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
        raise ValueError("bad array")
    return a


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=np.float64)
        k = int(problem["n_components"])
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        if k < 1 or k > min(n, m):
            return False
        if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
            return False
        U = _arr(solution["U"], (n, k))
        S = _arr(solution["S"], (k,))
        V = _arr(solution["V"], (m, k))

        if np.any(S < 0):
            return False
        I = np.eye(k)
        if np.max(np.abs(U.T @ U - I)) > _ORTH_TOL or np.max(np.abs(V.T @ V - I)) > _ORTH_TOL:
            return False

        nA = float(np.linalg.norm(A))
        err = float(np.linalg.norm(A - (U * S) @ V.T))
        with _single_thread():
            sv = np.linalg.svd(A, compute_uv=False)
        opt = float(np.sqrt(np.sum(sv[k:] ** 2)))
        if err > opt + _EXCESS_FRAC * nA:
            return False
        # S must really be the singular values belonging to the returned singular vectors: s_i = u_i^T A v_i
        rq = np.einsum("ij,ij->j", U, A @ V)
        if np.max(np.abs(S - rq)) > _S_CONSISTENCY * float(sv[0]):
            return False
        return True
    except Exception:
        return False
