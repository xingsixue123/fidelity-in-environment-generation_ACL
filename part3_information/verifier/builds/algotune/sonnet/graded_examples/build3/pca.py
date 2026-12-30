import numpy as np

_ORTHO_TOL = 1e-6      # max |V V^T - I|
_OBJ_RTOL = 1e-6       # relative shortfall of the captured variance w.r.t. the optimum
_ORDER_RTOL = 1e-6     # tolerance (relative to the largest component variance) of the "descending variance" order


def _is_solution_impl(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=np.float64)
        k = int(problem["n_components"])
        if X.ndim != 2 or k < 1 or not np.all(np.isfinite(X)):
            return False
        m, n = X.shape
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        Vr = np.asarray(solution)
        if Vr.dtype.kind not in "iuf" or Vr.shape != (k, n):
            return False
        V = Vr.astype(np.float64)
        if not np.all(np.isfinite(V)):
            return False

        # (1) orthonormal rows
        G = V @ V.T
        if np.max(np.abs(G - np.eye(k))) > _ORTHO_TOL:
            return False

        # (2) maximal captured variance of the centred data
        Xc = X - X.mean(axis=0)
        sv = np.linalg.svd(Xc, compute_uv=False)
        opt = float(np.sum(sv[:k] ** 2))
        proj = Xc @ V.T
        var = np.sum(proj * proj, axis=0)          # variance (sum of squares) captured by every component
        obj = float(np.sum(var))
        if obj < opt * (1.0 - _OBJ_RTOL) - 1e-12:
            return False

        # principal components come in order of decreasing explained variance
        top = float(np.max(var)) if var.size else 0.0
        if k > 1 and np.any(var[1:] > var[:-1] + _ORDER_RTOL * top + 1e-12):
            return False
        return True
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
