"""Validator for matrix_sqrt.

solution = {"sqrtm": {"X": X}} with X an n x n matrix of complex numbers (complex / real numbers,
numpy arrays, or strings such as "1+2j" as in the description). Accept iff X is finite,
||X @ X - A||_F <= 1e-7 * ||A||_F, and X is the *principal* root: every eigenvalue of X has real part
>= -1e-9 * max(1, ||X||_2) (A has no eigenvalues on the closed negative real axis here, so this
singles out the unique principal square root).
"""
import numbers

import numpy as np

_RES_TOL = 1e-7
_EIG_TOL = 1e-9


def _to_complex(v):
    if isinstance(v, (bool, np.bool_)):
        raise ValueError
    if isinstance(v, str):
        return complex(v.replace(" ", ""))
    if isinstance(v, (numbers.Number, np.number)):
        return complex(v)
    raise ValueError


def _complex_matrix(obj, n):
    if obj is None or isinstance(obj, (str, bytes, dict)):
        return None
    try:
        a = np.asarray(obj)
    except Exception:
        a = None
    if a is not None and a.dtype.kind in "iufc":
        out = a.astype(complex)
    else:
        try:
            rows = list(obj)
            if len(rows) != n:
                return None
            out = np.empty((n, n), dtype=complex)
            for i, row in enumerate(rows):
                if isinstance(row, (str, bytes, dict)):
                    return None
                row = list(row)
                if len(row) != n:
                    return None
                for j, v in enumerate(row):
                    out[i, j] = _to_complex(v)
        except Exception:
            return None
    if out.shape != (n, n):
        return None
    return out


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=complex)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "sqrtm" not in solution:
            return False
        inner = solution["sqrtm"]
        if not isinstance(inner, dict) or "X" not in inner:
            return False
        X = _complex_matrix(inner["X"], n)
        if X is None or not np.all(np.isfinite(X)):
            return False
        if n == 0:
            return True
        nA = float(np.linalg.norm(A))
        if float(np.linalg.norm(X @ X - A)) > _RES_TOL * nA:
            return False
        ev = np.linalg.eigvals(X)
        scale = max(1.0, float(np.linalg.norm(X, 2)))
        if np.any(ev.real < -_EIG_TOL * scale):
            return False
        return True
    except Exception:
        return False
