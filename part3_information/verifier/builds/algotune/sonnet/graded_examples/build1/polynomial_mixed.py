from contextlib import nullcontext

import numpy as np

try:
    from threadpoolctl import threadpool_limits
except Exception:  # pragma: no cover
    threadpool_limits = None

RTOL = 1e-6   # relative tolerance stated in the task description
ATOL = 1e-10  # tiny absolute floor for roots very close to 0


def _reference_roots(coeffs):
    ctx = threadpool_limits(limits=1) if threadpool_limits is not None else nullcontext()
    with ctx:
        return np.roots(coeffs)


def _check(problem, solution) -> bool:
    """The returned list must contain the roots of the polynomial (as a multiset, each within relative
    error 1e-6 of the reference np.roots result) and must be sorted by descending real part."""
    try:
        coeffs = np.asarray(problem, dtype=np.float64)
        if coeffs.ndim != 1 or coeffs.size < 2 or not np.all(np.isfinite(coeffs)):
            return False

        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        z = np.asarray(solution)
        if z.dtype.kind not in "fiuc" or z.ndim != 1:  # reject bool / object / 2-D (pairs) / ragged
            return False
        z = z.astype(np.complex128)
        if not np.all(np.isfinite(z.real)) or not np.all(np.isfinite(z.imag)):
            return False

        ref = np.asarray(_reference_roots(coeffs), dtype=np.complex128)
        if z.shape[0] != ref.shape[0]:
            return False
        N = ref.shape[0]
        if N == 0:
            return True

        # sorted by descending real part (ties / round-off in the real part: imaginary order not enforced)
        re = z.real
        slack = 1e-9 * (1.0 + np.abs(re[:-1]))
        if np.any(re[1:] > re[:-1] + slack):
            return False

        # multiset agreement with the reference roots
        ref_sorted = np.array(sorted(ref.tolist(), key=lambda c: (c.real, c.imag), reverse=True),
                              dtype=np.complex128)
        tol = RTOL * np.abs(ref_sorted) + ATOL
        if np.all(np.abs(z - ref_sorted) <= tol):  # fast path: same order as the reference
            return True

        # roots with equal real parts (conjugate pairs) may come in the other order: optimal assignment
        from scipy.optimize import linear_sum_assignment

        D = np.abs(z[:, None] - ref_sorted[None, :]) / tol[None, :]
        cost = D + 1e6 * (D > 1.0)  # first minimise the number of violations
        r, c = linear_sum_assignment(cost)
        return bool(np.all(D[r, c] <= 1.0))
    except Exception:
        return False


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
