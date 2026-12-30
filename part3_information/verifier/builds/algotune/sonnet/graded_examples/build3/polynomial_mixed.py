import contextlib
import numpy as np

try:
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None

_RTOL = 1e-6      # relative tolerance stated in the task description
_ABS_FLOOR = 1e-12


def _single_thread():
    try:
        return _tpl(limits=1) if _tpl is not None else contextlib.nullcontext()
    except Exception:
        return contextlib.nullcontext()


def _reference_roots(coeffs):
    # exactly the benchmark reference: numpy.roots on a single BLAS thread (the roots of the high-degree test
    # polynomials are numerically chaotic, so only this deterministic computation defines the expected answer)
    with _single_thread():
        return np.asarray(np.roots(coeffs), dtype=np.complex128)


def _matches(sol, ref) -> bool:
    if sol.shape != ref.shape:
        return False
    if ref.size == 0:
        return True
    # compare as multisets of roots (independent of how ties in the ordering were broken): optimal 1-1 matching
    from scipy.optimize import linear_sum_assignment
    D = np.abs(sol[:, None] - ref[None, :])
    r, c = linear_sum_assignment(D)
    err = D[r, c] / (np.abs(ref[c]) + _ABS_FLOOR)
    return bool(np.max(err) <= _RTOL)


def is_solution(problem, solution) -> bool:
    try:
        coeffs = np.asarray(problem, dtype=np.float64).reshape(-1)
        if coeffs.size == 0 or not np.all(np.isfinite(coeffs)):
            return False
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        arr = np.asarray(solution)
        if arr.dtype.kind not in "iufc" or arr.ndim != 1:
            return False
        sol = arr.astype(np.complex128)
        if not np.all(np.isfinite(sol)):
            return False

        if _matches(sol, _reference_roots(coeffs)):
            return True
        # The roots of these high-degree polynomials are numerically chaotic: the benchmark reference pins numpy.roots to
        # one BLAS thread, but a plain numpy.roots call in the same environment (default threading) is an equally
        # legitimate computation, so its result is accepted as well.
        return _matches(sol, np.asarray(np.roots(coeffs), dtype=np.complex128))
    except Exception:
        return False
