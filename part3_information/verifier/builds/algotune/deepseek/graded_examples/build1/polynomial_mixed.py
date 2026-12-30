"""Validator for the polynomial root-finding task."""
from contextlib import nullcontext
import numpy as np

try:
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None


def _single_thread_blas():
    if threadpool_limits is None:
        return nullcontext()
    return threadpool_limits(limits=1)


def _match_roots(roots, reference, tol=1e-6):
    n = len(reference)
    used = np.zeros(n, dtype=bool)
    for z in roots:
        best = -1
        best_err = np.inf
        for j, r in enumerate(reference):
            if used[j]:
                continue
            err = abs(z - r) / max(1.0, abs(r))
            if err < best_err:
                best_err = err
                best = j
        if best < 0 or best_err > tol:
            return False
        used[best] = True
    return True


def _to_complex(value):
    if isinstance(value, str):
        return complex(value)
    if isinstance(value, (complex, float, int, np.number)):
        return complex(value)
    # A two-element real/imaginary pair is also an unambiguous representation.
    arr = np.asarray(value)
    if arr.shape in ((2,),) and not np.iscomplexobj(arr):
        return complex(float(arr[0]), float(arr[1]))
    return complex(value)


def is_solution(problem, solution) -> bool:
    try:
        coeffs = np.asarray(problem, dtype=float)
        if coeffs.ndim != 1 or coeffs.size == 0:
            return False
        if not np.all(np.isfinite(coeffs)) or coeffs[0] == 0.0:
            return False
        roots_plain = np.roots(coeffs)
        n = len(roots_plain)
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != n:
            return False
        roots = np.asarray([_to_complex(z) for z in solution], dtype=complex)
        if not np.all(np.isfinite(roots)):
            return False

        # Required ordering: descending real part, then descending imaginary part.
        order_tol = 1e-9
        for i in range(n - 1):
            a, b = roots[i], roots[i + 1]
            if a.real < b.real - order_tol:
                return False
            if abs(a.real - b.real) <= order_tol and a.imag < b.imag - order_tol:
                return False

        # The polynomial is frequently ill-conditioned.  Most solvers use the
        # ordinary LAPACK result; only if that does not match do we also try the
        # single-threaded BLAS result used by the task module's solve().
        if _match_roots(roots, roots_plain):
            return True
        if threadpool_limits is not None:
            try:
                with _single_thread_blas():
                    roots_limited = np.roots(coeffs)
                return _match_roots(roots, roots_limited)
            except Exception:
                return False
        return False
    except Exception:
        return False
