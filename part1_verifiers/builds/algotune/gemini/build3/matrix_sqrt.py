"""Validator for matrix_sqrt."""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def _parse_complex_scalar(val: Any) -> complex | None:
    if isinstance(val, (bool, np.bool_)):
        return None
    if isinstance(val, (int, float, complex, np.integer, np.floating, np.complexfloating)):
        c = complex(val)
    elif isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        try:
            c = complex(s)
        except ValueError:
            return None
    else:
        return None
    if not (math.isfinite(c.real) and math.isfinite(c.imag)):
        return None
    return c


def _parse_complex_2d(obj: Any) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2:
            return None
        if obj.size == 0:
            return obj.astype(np.complex128)
        if (
            np.issubdtype(obj.dtype, np.integer)
            or np.issubdtype(obj.dtype, np.floating)
            or np.issubdtype(obj.dtype, np.complexfloating)
        ):
            out = obj.astype(np.complex128, copy=False)
            if not (np.all(np.isfinite(out.real)) and np.all(np.isfinite(out.imag))):
                return None
            return out
        if obj.dtype == np.bool_:
            return None
        # String or object ndarray: parse elementwise
        n_rows, n_cols = obj.shape
        out = np.empty((n_rows, n_cols), dtype=np.complex128)
        for i in range(n_rows):
            for j in range(n_cols):
                c = _parse_complex_scalar(obj[i, j])
                if c is None:
                    return None
                out[i, j] = c
        return out

    # Python list/tuple
    n_rows = len(obj)
    if n_rows == 0:
        return np.empty((0, 0), dtype=np.complex128)
    first_row = obj[0]
    if not isinstance(first_row, (list, tuple, np.ndarray)):
        return None
    n_cols = len(first_row)

    # Fast path for numeric lists
    try:
        arr = np.asarray(obj)
        if (
            arr.ndim == 2
            and arr.shape == (n_rows, n_cols)
            and (
                np.issubdtype(arr.dtype, np.integer)
                or np.issubdtype(arr.dtype, np.floating)
                or np.issubdtype(arr.dtype, np.complexfloating)
            )
        ):
            # Guard against mixed bool+numeric Python lists
            for row in obj:
                if isinstance(row, (list, tuple)) and any(isinstance(v, (bool, np.bool_)) for v in row):
                    return None
            out = arr.astype(np.complex128, copy=False)
            if not (np.all(np.isfinite(out.real)) and np.all(np.isfinite(out.imag))):
                return None
            return out
    except Exception:
        pass

    # General path (e.g. complex strings like "2.16+0.23j")
    out = np.empty((n_rows, n_cols), dtype=np.complex128)
    for i, row in enumerate(obj):
        if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != n_cols:
            return None
        for j, val in enumerate(row):
            c = _parse_complex_scalar(val)
            if c is None:
                return None
            out[i, j] = c
    return out


def is_solution(problem: Any, solution: Any) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "matrix" not in problem or "sqrtm" not in solution:
            return False

        A = _parse_complex_2d(problem["matrix"])
        if A is None or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]

        sqrtm_dict = solution["sqrtm"]
        if not isinstance(sqrtm_dict, dict) or "X" not in sqrtm_dict:
            return False

        X = _parse_complex_2d(sqrtm_dict["X"])
        if X is None or X.shape != (n, n):
            return False

        if n == 0:
            return True

        # 1. Check X @ X == A
        diff = X @ X - A
        norm_A = float(np.linalg.norm(A, ord="fro"))
        max_A = float(np.max(np.abs(A)))
        if float(np.linalg.norm(diff, ord="fro")) > 1e-5 * norm_A + 1e-12:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-12:
            return False

        # 2. Check principal square root condition: eigenvalues of X have non-negative real parts
        # (and non-negative imaginary part when real part is 0, i.e., branch cut on negative real axis)
        eigvals = np.linalg.eigvals(X)
        eig_scale = float(np.max(np.abs(eigvals)))
        eig_tol = 1e-6 * eig_scale + 1e-12
        if np.any(eigvals.real < -eig_tol):
            return False
        near_imag_axis = np.abs(eigvals.real) <= eig_tol
        if np.any(near_imag_axis & (eigvals.imag < -eig_tol)):
            return False

        return True
    except Exception:
        return False
