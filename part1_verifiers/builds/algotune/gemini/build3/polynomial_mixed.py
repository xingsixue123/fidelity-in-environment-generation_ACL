"""Validator for polynomial_mixed."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.optimize import linear_sum_assignment


def _parse_complex_1d(obj: Any, expected_len: int) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None
        if expected_len == 0:
            return np.empty(0, dtype=np.complex128)
        if not (
            np.issubdtype(obj.dtype, np.integer)
            or np.issubdtype(obj.dtype, np.floating)
            or np.issubdtype(obj.dtype, np.complexfloating)
        ):
            return None
        out = obj.astype(np.complex128, copy=False)
        if not (np.all(np.isfinite(out.real)) and np.all(np.isfinite(out.imag))):
            return None
        return out

    if len(obj) != expected_len:
        return None
    out = np.empty(expected_len, dtype=np.complex128)
    for i, val in enumerate(obj):
        if isinstance(val, (bool, np.bool_)):
            return None
        if not isinstance(val, (int, float, complex, np.integer, np.floating, np.complexfloating)):
            return None
        c = complex(val)
        if not (math.isfinite(c.real) and math.isfinite(c.imag)):
            return None
        out[i] = c
    return out


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, (list, tuple, np.ndarray)):
            return False
        coeffs = np.asarray(problem, dtype=np.float64)
        if coeffs.ndim != 1 or coeffs.size == 0 or not np.all(np.isfinite(coeffs)):
            return False

        # Strip leading zeros identically to numpy.roots
        nonzero = np.flatnonzero(coeffs)
        if nonzero.size == 0:
            return False
        trimmed = coeffs[int(nonzero[0]):]
        deg = int(trimmed.size - 1)

        sol = _parse_complex_1d(solution, deg)
        if sol is None:
            return False
        if deg == 0:
            return True

        # 1. Verify descending order by (real, imag)
        for i in range(deg - 1):
            z1, z2 = sol[i], sol[i + 1]
            scale = max(1.0, abs(z1), abs(z2))
            if z1.real < z2.real - 1e-9 * scale:
                return False
            # If real parts are equal (or z1.real <= z2.real within tie), imag must be non-increasing
            if z1.real <= z2.real and z1.imag < z2.imag - 1e-9 * scale:
                return False

        # 2. Compute reference roots and match optimally (handles near-tied conjugate pairs cleanly)
        ref_roots = np.roots(trimmed).astype(np.complex128)
        if ref_roots.size != deg:
            return False

        dist_mat = np.abs(sol[:, None] - ref_roots[None, :])
        row_ind, col_ind = linear_sum_assignment(dist_mat)
        matched_errs = dist_mat[row_ind, col_ind]
        matched_ref = np.abs(ref_roots[col_ind])

        # Task description specifies relative error tolerance of 1e-6 (with 1e-6 floor near 0)
        tols = 1e-6 * matched_ref + 1e-6
        if np.any(matched_errs > tols):
            return False

        return True
    except Exception:
        return False
