"""Validator for the polynomial_mixed task."""

from __future__ import annotations

from contextlib import nullcontext

import numpy as np
from scipy.optimize import linear_sum_assignment

try:
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None


def _single_thread_blas():
    if threadpool_limits is None:
        return nullcontext()
    return threadpool_limits(limits=1)


def _to_complex_1d(obj) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return None
        if (
            np.issubdtype(obj.dtype, np.complexfloating)
            or np.issubdtype(obj.dtype, np.floating)
            or np.issubdtype(obj.dtype, np.integer)
        ):
            arr = obj.astype(np.complex128, copy=False)
            return arr if np.all(np.isfinite(arr)) else None
        if obj.dtype == object:
            vals = []
            for v in obj.tolist():
                if isinstance(v, (bool, np.bool_)) or not isinstance(
                    v, (int, float, complex, np.integer, np.floating, np.complexfloating)
                ):
                    return None
                c = complex(v)
                if not (np.isfinite(c.real) and np.isfinite(c.imag)):
                    return None
                vals.append(c)
            return np.array(vals, dtype=np.complex128)
        return None

    vals = []
    for v in obj:
        if isinstance(v, (bool, np.bool_)) or not isinstance(
            v, (int, float, complex, np.integer, np.floating, np.complexfloating)
        ):
            return None
        c = complex(v)
        if not (np.isfinite(c.real) and np.isfinite(c.imag)):
            return None
        vals.append(c)
    return np.array(vals, dtype=np.complex128)


def _is_sorted_descending(roots: np.ndarray) -> bool:
    """Check roots are sorted descending by (real, imag) with tie tolerance for conjugate pairs."""
    n = roots.size
    for i in range(n - 1):
        a, b = roots[i], roots[i + 1]
        tol_r = 1e-6 * max(1.0, abs(a.real), abs(b.real))
        if a.real < b.real - tol_r:
            return False
        if abs(a.real - b.real) <= tol_r and a.real <= b.real:
            tol_i = 1e-6 * max(1.0, abs(a.imag), abs(b.imag))
            if a.imag < b.imag - tol_i:
                return False
    return True


def is_solution(problem, solution) -> bool:
    """Validate all roots of a real polynomial sorted descending by (real, imag)."""
    try:
        if not isinstance(problem, (list, tuple, np.ndarray)):
            return False
        coeffs = np.asarray(problem, dtype=np.float64)
        if coeffs.ndim != 1 or coeffs.size == 0 or not np.all(np.isfinite(coeffs)):
            return False

        # Strip leading zero coefficients.
        nz = np.flatnonzero(coeffs != 0.0)
        if nz.size == 0:
            return False
        coeffs = coeffs[int(nz[0]) :]
        degree = coeffs.size - 1

        cand = _to_complex_1d(solution)
        if cand is None or cand.size != degree:
            return False

        if degree == 0:
            return True

        # 1. Verify descending order by (real, imag).
        if not _is_sorted_descending(cand):
            return False

        # 2. Compute deterministic reference roots via np.roots.
        with _single_thread_blas():
            ref = np.roots(coeffs).astype(np.complex128)
        if ref.size != degree or not np.all(np.isfinite(ref)):
            return False

        # 3. Optimal 1-to-1 matching between candidate and reference roots (handles tie swaps).
        cost_matrix = np.abs(cand[:, np.newaxis] - ref[np.newaxis, :])
        row_ind, col_ind = linear_sum_assignment(cost_matrix)
        matched_errs = cost_matrix[row_ind, col_ind]
        ref_matched = ref[col_ind]
        tols = 1e-6 * np.abs(ref_matched) + 1e-7
        if np.all(matched_errs <= tols):
            return True

        # 4. Backward-stability fallback for high-degree ill-conditioned polynomials where
        #    two exact float64 solvers legitimately disagree on root locations:
        #    accept if reconstructed monic polynomial matches to <= 1e-9 (including zero imag part)
        #    and every root satisfies |p(r)| <= 1e-7 * condition-scaled polynomial bound.
        monic = coeffs / coeffs[0]
        recon = np.poly(cand)
        if recon.shape == monic.shape and np.all(np.isfinite(recon)):
            monic_norm = max(1.0, float(np.linalg.norm(monic)))
            back_err = float(np.linalg.norm(recon - monic)) / monic_norm
            if back_err <= 1e-9:
                p_vals = np.abs(np.polyval(monic, cand))
                p_bounds = np.polyval(np.abs(monic), np.abs(cand))
                if np.all(p_vals <= 1e-7 * np.maximum(1.0, p_bounds)):
                    return True

        return False
    except Exception:
        return False
