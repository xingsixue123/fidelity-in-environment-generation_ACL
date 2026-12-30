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


_ORTH_TOL = 1e-6     # max |G^T G - I| and max |G G^T - I|
_OBJ_RTOL = 1e-7     # relative excess of ||GA - B||_F^2 over the optimum
_CLOSE_TOL = 1e-4    # max |G - G*| (optimum is unique when B A^T is well conditioned)


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        g = np.asarray(solution["solution"])
        if g.dtype.kind not in "fiu":
            return False
        G = g.astype(float)
        if G.shape != (n, n) or not np.all(np.isfinite(G)):
            return False

        # orthogonality
        I = np.eye(n)
        if np.max(np.abs(G.T @ G - I)) > _ORTH_TOL or np.max(np.abs(G @ G.T - I)) > _ORTH_TOL:
            return False

        # optimality
        with _single_thread():
            M = B @ A.T
            U, S, Vt = np.linalg.svd(M)
        Gs = U @ Vt
        opt = float(np.sum((Gs @ A - B) ** 2))
        val = float(np.sum((G @ A - B) ** 2))
        if val > opt + _OBJ_RTOL * max(opt, 1e-12) + 1e-9:
            return False
        # unique optimum when M is well conditioned: the solution must coincide with it
        if S.size and S[-1] > 1e-8 * S[0]:
            if np.max(np.abs(G - Gs)) > _CLOSE_TOL:
                return False
        return True
    except Exception:
        return False
