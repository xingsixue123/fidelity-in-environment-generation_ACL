"""Validator for the matrix_sqrt task."""

from __future__ import annotations

import numpy as np


def _parse_complex_scalar(val) -> complex | None:
    if isinstance(val, (bool, np.bool_)):
        return None
    if isinstance(val, (int, float, complex, np.integer, np.floating, np.complexfloating)):
        c = complex(val)
    elif isinstance(val, str):
        s = val.strip().replace(" ", "")
        if not s:
            return None
        try:
            c = complex(s)
        except Exception:
            return None
    else:
        return None
    if not (np.isfinite(c.real) and np.isfinite(c.imag)):
        return None
    return c


def _to_complex_matrix(obj) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2:
            return None
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return None
        if (
            np.issubdtype(obj.dtype, np.complexfloating)
            or np.issubdtype(obj.dtype, np.floating)
            or np.issubdtype(obj.dtype, np.integer)
        ):
            arr = obj.astype(np.complex128, copy=False)
            if not np.all(np.isfinite(arr)):
                return None
            return arr
        # Handle string or object arrays (e.g. "1+2j" per description).
        rows, cols = obj.shape
        out = np.empty((rows, cols), dtype=np.complex128)
        for i in range(rows):
            for j in range(cols):
                c = _parse_complex_scalar(obj[i, j])
                if c is None:
                    return None
                out[i, j] = c
        return out

    # Python list/tuple
    if len(obj) == 0:
        return np.empty((0, 0), dtype=np.complex128)
    first_len = None
    rows_parsed = []
    for row in obj:
        if not isinstance(row, (list, tuple, np.ndarray)):
            return None
        if isinstance(row, np.ndarray):
            if row.ndim != 1 or row.dtype == np.bool_ or np.issubdtype(row.dtype, np.bool_):
                return None
            if first_len is None:
                first_len = row.shape[0]
            elif row.shape[0] != first_len:
                return None
            if (
                np.issubdtype(row.dtype, np.complexfloating)
                or np.issubdtype(row.dtype, np.floating)
                or np.issubdtype(row.dtype, np.integer)
            ):
                rc = row.astype(np.complex128, copy=False)
                if not np.all(np.isfinite(rc)):
                    return None
                rows_parsed.append(rc)
                continue
        else:
            if first_len is None:
                first_len = len(row)
            elif len(row) != first_len:
                return None
        parsed_row = np.empty(first_len, dtype=np.complex128)
        for j, elem in enumerate(row):
            c = _parse_complex_scalar(elem)
            if c is None:
                return None
            parsed_row[j] = c
        rows_parsed.append(parsed_row)
    return np.vstack(rows_parsed) if rows_parsed else np.empty((0, 0), dtype=np.complex128)


def is_solution(problem, solution) -> bool:
    """Validate principal matrix square root X such that X @ X = A and Re(eig(X)) >= 0."""
    try:
        if not isinstance(problem, dict) or "matrix" not in problem:
            return False
        A = _to_complex_matrix(problem["matrix"])
        if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]

        if not isinstance(solution, dict) or "sqrtm" not in solution:
            return False
        sqrtm_dict = solution["sqrtm"]
        if not isinstance(sqrtm_dict, dict) or "X" not in sqrtm_dict:
            return False

        X = _to_complex_matrix(sqrtm_dict["X"])
        if X is None or X.shape != (n, n):
            return False

        if n == 0:
            return True

        # 1. Verify X @ X == A.
        diff = X @ X - A
        fro_A = float(np.linalg.norm(A, "fro"))
        max_A = float(np.max(np.abs(A)))
        if float(np.linalg.norm(diff, "fro")) > 1e-5 * fro_A + 1e-12:
            return False
        if float(np.max(np.abs(diff))) > 1e-5 * max_A + 1e-12:
            return False

        # 2. Verify principal branch: eigenvalues of X lie in the closed right half-plane
        # with arg(lambda) in (-pi/2, pi/2] (negative real eigenvalues of A map to +i*sqrt(|lam|)).
        eigs = np.linalg.eigvals(X)
        if not np.all(np.isfinite(eigs)):
            return False
        eig_max = float(np.max(np.abs(eigs)))
        tol_eig = 1e-5 * eig_max + 1e-12
        if np.any(eigs.real < -tol_eig):
            return False
        # On the imaginary axis (|Re(lam)| <= tol_eig and |Im(lam)| > tol_eig), require Im(lam) > 0.
        on_imag_axis = (np.abs(eigs.real) <= tol_eig) & (np.abs(eigs.imag) > tol_eig)
        if np.any(eigs.imag[on_imag_axis] < -tol_eig):
            return False

        return True
    except Exception:
        return False
