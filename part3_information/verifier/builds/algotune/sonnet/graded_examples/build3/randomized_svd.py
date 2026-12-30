import contextlib
import numpy as np

try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None

_ORTHO_TOL = 1e-4     # max |U^T U - I|, |V^T V - I|  (float32 randomized solvers reach ~2e-6)
_DELTA = 0.03         # ||A - U S V^T||_F^2 <= best_k^2 + _DELTA * (sum of the k largest sigma^2): at most ~3% of the optimal
                      # captured energy may be lost (the owner accepts an un-iterated float32 sketch that loses <= 1.2%)
_ERR_FLOOR = 1e-12    # relative slack for noise-free low-rank inputs


def _single_thread():
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        k = int(problem["n_components"])
        if k < 1 or k > min(n, m):
            return False
        if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
            return False

        def arr(x):
            if x is None or isinstance(x, (str, bytes, dict)):
                return None
            a = np.asarray(x)
            if a.dtype.kind not in "iuf":
                return None
            a = a.astype(np.float64)
            return a if np.all(np.isfinite(a)) else None

        U, S, V = arr(solution["U"]), arr(solution["S"]), arr(solution["V"])
        if U is None or S is None or V is None:
            return False
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        # singular values: non-negative and in descending order
        if np.any(S < 0) or np.any(np.diff(S) > 1e-6 * max(1.0, float(S[0]))):
            return False
        # orthonormal singular vectors
        I = np.eye(k)
        if np.max(np.abs(U.T @ U - I)) > _ORTHO_TOL or np.max(np.abs(V.T @ V - I)) > _ORTHO_TOL:
            return False

        with _single_thread():
            from scipy.linalg import svd
            sv = svd(A, compute_uv=False)
        normA = float(np.linalg.norm(A))
        best2 = float(np.sum(sv[k:] ** 2))        # squared error of the best rank-k approximation
        topk = float(np.sum(sv[:k] ** 2))          # energy that a rank-k approximation can capture at most
        err2 = float(np.sum((A - (U * S) @ V.T) ** 2))
        return bool(err2 <= best2 + _DELTA * topk + _ERR_FLOOR * normA * normA)
    except Exception:
        return False
