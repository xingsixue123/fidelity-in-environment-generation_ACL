"""Validator for polynomial_mixed.

As stated in the description, the answer must agree with the reference solution (np.roots, single-threaded BLAS,
exactly as in the task module) within a relative error of 1e-6: ||c - r||_2 <= 1e-6 ||r||_2 after pairing every
returned root with a reference root (optimal assignment). The answer must contain exactly one value per root
(real or complex numbers) and be sorted in descending order of real part (ties within 1e-9 * max(1, max|r|) are
not order-checked, so conjugate pairs / near-equal real parts may come in either order).
(If that fails, agreement with np.roots run under the process's default BLAS threading is also accepted, because
for these instances the np.roots result depends on the BLAS thread count.)
NOTE: for these high-degree, clustered-root instances np.roots is far from the exact roots; the description makes
the reference output the ground truth, so that is what is checked.
"""
from contextlib import nullcontext

import numpy as np

try:  # same optional dependency handling as the task module
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None

_REL = 1e-6
_ORDER_TOL = 1e-9


def _single_thread_blas():
    if threadpool_limits is None:
        return nullcontext()
    return threadpool_limits(limits=1)


def _check(problem, solution):
    coeffs = [float(c) for c in problem]
    with _single_thread_blas():
        ref = np.roots(coeffs)
    ref = np.array(sorted(ref, key=lambda z: (z.real, z.imag), reverse=True), dtype=np.complex128)
    m = ref.size

    if isinstance(solution, (str, bytes, dict)) or solution is None:
        return False
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1 or (solution.size and solution.dtype.kind not in "iufc"):
            return False
        c = solution.astype(np.complex128)
    elif not isinstance(solution, (list, tuple)):
        return False
    else:
        vals = []
        for v in solution:
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, complex, np.number)):
                return False
            vals.append(complex(v))
        c = np.array(vals, dtype=np.complex128)
    if c.shape != (m,):
        return False
    if m == 0:
        return True
    if not np.all(np.isfinite(c)):
        return False

    scale = max(1.0, float(np.max(np.abs(ref))))
    # descending by real part (up to tolerance)
    if np.any(np.diff(c.real) > _ORDER_TOL * scale):
        return False

    if _agrees(c, ref):
        return True
    # np.roots output depends on BLAS threading for these ill-conditioned instances; also accept agreement with
    # np.roots computed under this process's default threading (same reference method).
    alt = np.roots(coeffs)
    alt = np.array(sorted(alt, key=lambda z: (z.real, z.imag), reverse=True), dtype=np.complex128)
    if np.array_equal(alt, ref):
        return False
    return _agrees(c, alt)


def _agrees(c, ref):
    """||c - ref|| <= 1e-6 ||ref|| after pairing (in-order first, optimal assignment otherwise)."""
    tol = _REL * max(float(np.linalg.norm(ref)), 1e-300)
    if np.linalg.norm(c - ref) <= tol:
        return True
    from scipy.optimize import linear_sum_assignment
    C = np.abs(c[:, None] - ref[None, :])
    a, b = linear_sum_assignment(C)
    return bool(np.linalg.norm(c[a] - ref[b]) <= tol)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
