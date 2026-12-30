"""Validator for the polynomial_mixed task.

Following the task description, a solution is valid iff it agrees with the reference roots (numpy.roots) within a
relative tolerance of 1e-6:
  * exactly deg(p) finite roots (complex, real or strings such as "(1+2j)");
  * roots listed in descending order of real part (pairs whose real parts agree within the tolerance - e.g. the two
    members of a conjugate pair - may appear in either order);
  * an optimal one-to-one matching to the reference roots with |z - r| <= 1e-6 * |r| + 1e-9 for every pair.
The reference is computed with single-threaded BLAS (as in the task module); for large degrees LAPACK results can
depend on the thread count, so a root set matching numpy.roots under the default threading is accepted as well.
"""
from contextlib import nullcontext

import numpy as np
from scipy.optimize import linear_sum_assignment

RTOL = 1e-6
ATOL = 1e-9

try:  # same mechanism as the task module (threadpoolctl ships with scikit-learn)
    from threadpoolctl import threadpool_limits as _tpl
except Exception:  # pragma: no cover
    _tpl = None


def _single_thread():
    if _tpl is None:
        return nullcontext()
    try:
        return _tpl(limits=1)
    except Exception:
        return nullcontext()


def _parse(solution):
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return None
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1:
            return None
        items = solution.tolist()
    else:
        if not isinstance(solution, (list, tuple)):
            return None
        items = list(solution)
    out = np.empty(len(items), dtype=np.complex128)
    for i, v in enumerate(items):
        if isinstance(v, (bool, np.bool_, bytes)) or v is None:
            return None
        if isinstance(v, (str, np.str_)):
            v = complex(str(v).replace(" ", ""))
        elif isinstance(v, (list, tuple, dict, set, np.ndarray)):
            return None
        out[i] = complex(v)
    if not np.all(np.isfinite(out)):
        return None
    return out


def _matches(z, r):
    if z.shape != r.shape:
        return False
    if z.size == 0:
        return True
    # fast path: identical ordering after a lexicographic sort
    zs = z[np.lexsort((z.imag, z.real))]
    rs = r[np.lexsort((r.imag, r.real))]
    if np.all(np.abs(zs - rs) <= RTOL * np.abs(rs) + ATOL):
        return True
    cost = np.abs(z[:, None] - r[None, :])
    i, j = linear_sum_assignment(cost)
    return bool(np.all(cost[i, j] <= RTOL * np.abs(r[j]) + ATOL))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    coeffs = np.asarray(problem, dtype=np.float64)
    z = _parse(solution)
    if z is None:
        return False
    with _single_thread():
        ref1 = np.roots(coeffs)
    if z.shape != ref1.shape:
        return False
    # descending order of real parts (ties within tolerance may come in any order)
    if z.size > 1:
        re = z.real
        tol = RTOL * np.maximum(np.abs(z[:-1]), np.abs(z[1:])) + ATOL
        if np.any(re[1:] > re[:-1] + tol):
            return False
    if _matches(z, ref1):
        return True
    ref2 = np.roots(coeffs)  # default BLAS threading
    if np.array_equal(ref1, ref2):
        return False
    return _matches(z, ref2)
