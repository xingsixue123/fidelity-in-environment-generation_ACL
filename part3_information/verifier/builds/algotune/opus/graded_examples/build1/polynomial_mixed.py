"""Validator for polynomial_mixed.

As the description states, the answer must agree with the reference roots (np.roots under
single-threaded BLAS, sorted by (real, imag) descending -- exactly the reference solve) within a
relative error of 1e-6: ||candidate - reference||_2 / ||reference||_2 <= 1e-6, where candidate roots
are paired with reference roots by an optimal assignment (robust to the order of near-equal real
parts). The candidate list must have the same length and be sorted by real part in descending order
(tolerance 1e-5 * max(1, max|root|)), with exactly tied real parts (conjugate pairs) ordered by
descending imaginary part. Entries may be complex/real numbers (Python or numpy) or strings
like "(1+2j)". (The degree-n polynomials here are so ill-conditioned that the reference computation,
not the exact roots, is the only usable yardstick, which is what the description prescribes.)
"""
import numbers
from contextlib import nullcontext

import numpy as np

_RTOL = 1e-6
_SORT_TOL = 1e-5
_TIE_TOL = 1e-12


def _single_thread_blas():
    # same approach as the task module (threadpoolctl ships with scikit-learn)
    try:
        from threadpoolctl import threadpool_limits

        return threadpool_limits(limits=1)
    except Exception:
        pass
    try:
        from sklearn.utils.parallel import _get_threadpool_controller

        return _get_threadpool_controller().limit(limits=1)
    except Exception:
        return nullcontext()


def _to_complex(v):
    if isinstance(v, (bool, np.bool_)):
        raise ValueError
    if isinstance(v, str):
        return complex(v.replace(" ", ""))
    if isinstance(v, (numbers.Number, np.number)):
        return complex(v)
    raise ValueError


def _candidate(solution):
    if solution is None or isinstance(solution, (str, bytes, dict)):
        return None
    if isinstance(solution, np.ndarray):
        if solution.ndim != 1:
            return None
        if solution.dtype.kind in "iufc":
            return solution.astype(complex)
    try:
        return np.array([_to_complex(v) for v in solution], dtype=complex)
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        coeffs = problem
        with _single_thread_blas():
            computed = np.roots(coeffs)
        ref = np.array(sorted(computed, key=lambda z: (z.real, z.imag), reverse=True), dtype=complex)
        cand = _candidate(solution)
        if cand is None or cand.shape != ref.shape:
            return False
        if not np.all(np.isfinite(cand)):
            return False
        if ref.size == 0:
            return True
        scale = max(1.0, float(np.max(np.abs(ref))))
        # descending by real part (tolerant), and for exactly tied real parts (conjugate pairs)
        # descending by imaginary part
        d_re = np.diff(cand.real)
        if np.any(d_re > _SORT_TOL * scale):
            return False
        tie = np.abs(d_re) <= _TIE_TOL * scale
        if np.any(tie & (np.diff(cand.imag) > _SORT_TOL * scale)):
            return False
        from scipy.optimize import linear_sum_assignment

        C = np.abs(cand[:, None] - ref[None, :]) ** 2
        r, c = linear_sum_assignment(C)
        err = float(np.sqrt(np.sum(C[r, c])))
        nref = float(np.linalg.norm(ref))
        return bool(err <= _RTOL * max(nref, 1e-300))
    except Exception:
        return False
