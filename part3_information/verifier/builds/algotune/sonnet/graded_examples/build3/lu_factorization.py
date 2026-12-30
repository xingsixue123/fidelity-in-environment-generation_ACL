import numpy as np

_TRI_TOL = 1e-9     # allowed magnitude of entries that must be zero (and deviation of unit diagonal / permutation entries)
_RES_REL = 1e-8     # allowed max-norm residual of A - P L U, relative to max(1, max|A|)


def _mat(x, n):
    a = np.asarray(x)
    if a.dtype.kind not in "iufb" or a.shape != (n, n):
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _is_solution_impl(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or A.shape[0] == 0 or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "LU" not in solution:
            return False
        lu = solution["LU"]
        if not isinstance(lu, dict) or not all(k in lu for k in ("P", "L", "U")):
            return False
        P = _mat(lu["P"], n)
        L = _mat(lu["L"], n)
        U = _mat(lu["U"], n)
        if P is None or L is None or U is None:
            return False
        # P: a permutation matrix (0/1 entries, exactly one 1 in every row and column)
        Pr = np.round(P)
        if np.max(np.abs(P - Pr)) > _TRI_TOL or Pr.min() < 0 or Pr.max() > 1:
            return False
        if not (np.all(Pr.sum(axis=0) == 1) and np.all(Pr.sum(axis=1) == 1)):
            return False
        # L: lower triangular with unit diagonal; U: upper triangular
        if np.max(np.abs(np.diag(L) - 1.0)) > _TRI_TOL:
            return False
        if n > 1:
            if np.max(np.abs(np.triu(L, 1))) > _TRI_TOL:
                return False
            if np.max(np.abs(np.tril(U, -1))) > _TRI_TOL:
                return False
        # A = P L U
        scale = max(1.0, float(np.max(np.abs(A))))
        R = A - Pr @ L @ U
        return bool(np.max(np.abs(R)) <= _RES_REL * scale)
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
