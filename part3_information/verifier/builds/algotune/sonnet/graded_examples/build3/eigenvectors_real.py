import numpy as np

_TOL = 1e-6


def _to_float_array(x):
    a = np.asarray(x)
    if a.dtype.kind not in "iuf":
        # booleans / complex / object / strings are not valid real numbers here
        return None
    return a.astype(np.float64)


def _is_solution_impl(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if n == 0:
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        w = _to_float_array(solution[0])
        V = _to_float_array(solution[1])
        if w is None or V is None:
            return False
        if w.shape != (n,) or V.shape != (n, n):
            return False
        if not (np.all(np.isfinite(w)) and np.all(np.isfinite(V))):
            return False

        true_w = np.linalg.eigvalsh((A + A.T) / 2.0)[::-1]
        s = max(1.0, float(np.max(np.abs(true_w))))

        # eigenvalues: descending, and equal to the true spectrum
        if n > 1 and np.any(w[:-1] < w[1:] - 1e-9 * s):
            return False
        if np.max(np.abs(w - true_w)) > _TOL * s:
            return False

        def ok(E):
            # rows of E are the eigenvectors: orthonormal, and A e_i = w_i e_i
            G = E @ E.T
            if np.max(np.abs(G - np.eye(n))) > _TOL:
                return False
            R = A @ E.T - E.T * w[None, :]
            if np.max(np.linalg.norm(R, axis=0)) > _TOL * s:
                return False
            return True

        # the reference returns one eigenvector per row; the description's example shows them as columns -> accept both
        return bool(ok(V) or ok(V.T))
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
