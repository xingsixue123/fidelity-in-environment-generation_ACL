import numpy as np

_ORTHO_TOL = 1e-6    # max |G^T G - I| and |G G^T - I|
_OBJ_RTOL = 1e-7     # relative excess of ||GA - B||_F^2 over the optimum


def _is_solution_impl(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=np.float64)
        B = np.asarray(problem["B"], dtype=np.float64)
        if A.ndim != 2 or A.shape != B.shape or not (np.all(np.isfinite(A)) and np.all(np.isfinite(B))):
            return False
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        Gr = np.asarray(solution["solution"])
        n = A.shape[0]
        if Gr.dtype.kind not in "iuf" or Gr.shape != (n, n):
            return False
        G = Gr.astype(np.float64)
        if not np.all(np.isfinite(G)):
            return False
        I = np.eye(n)
        if np.max(np.abs(G.T @ G - I)) > _ORTHO_TOL or np.max(np.abs(G @ G.T - I)) > _ORTHO_TOL:
            return False
        # optimal value of min_G ||GA - B||_F^2 over orthogonal G: ||A||^2 + ||B||^2 - 2 * (sum of singular values of B A^T)
        sv = np.linalg.svd(B @ A.T, compute_uv=False)
        opt = float(np.sum(A * A) + np.sum(B * B) - 2.0 * np.sum(sv))
        opt = max(opt, 0.0)
        R = G @ A - B
        val = float(np.sum(R * R))
        scale = float(np.sum(A * A) + np.sum(B * B))
        return bool(val <= opt + _OBJ_RTOL * max(opt, 1e-3 * scale, 1e-12))
    except Exception:
        return False


# --- BLAS oversubscription on busy many-core machines can make dense linear algebra orders of magnitude slower;
# run the check on a single BLAS thread when threadpoolctl (a scikit-learn dependency) is available.
try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None


def _single_thread():
    import contextlib
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def is_solution(problem, solution) -> bool:
    try:
        with _single_thread():
            return bool(_is_solution_impl(problem, solution))
    except Exception:
        return False
