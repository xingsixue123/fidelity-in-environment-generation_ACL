"""Validator for the matrix_sqrt task.

The principal square root X of A is characterised by X @ X = A and spec(X) in the closed right half plane.
We require
  * X has shape (n, n), finite (complex numbers, real numbers or strings such as "1+2j" are accepted),
  * ||X @ X - A||_F <= 1e-8 * ||A||_F,
  * every eigenvalue mu of X has Re(mu) >= -1e-9 * max|mu|  (rules out non-principal roots).
"""
import numpy as np

RES_RTOL = 1e-8
EIG_TOL = 1e-9


def _parse_scalar(v):
    if isinstance(v, (bool, np.bool_)):
        raise TypeError
    if isinstance(v, (str, np.str_)):
        return complex(str(v).replace(" ", ""))
    if isinstance(v, bytes):
        raise TypeError
    return complex(v)


def _complex_matrix(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    arr = None
    try:
        arr = np.asarray(x)
    except Exception:
        arr = None
    if arr is None or arr.dtype == object or arr.dtype.kind not in "iufc":
        try:
            if not isinstance(x, (list, tuple, np.ndarray)):
                return None
            rows = list(x)
            if len(rows) != n:
                return None
            out = np.empty((n, n), dtype=np.complex128)
            for i, row in enumerate(rows):
                if not isinstance(row, (list, tuple, np.ndarray)):
                    return None
                row = list(row)
                if len(row) != n:
                    return None
                for j, v in enumerate(row):
                    out[i, j] = _parse_scalar(v)
            arr = out
        except Exception:
            return None
    arr = np.asarray(arr, dtype=np.complex128)
    if arr.shape != (n, n) or not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    A = problem["matrix"]
    A = _complex_matrix(A, len(A))
    if A is None:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "sqrtm" not in solution:
        return False
    inner = solution["sqrtm"]
    if not isinstance(inner, dict) or "X" not in inner:
        return False
    X = _complex_matrix(inner["X"], n)
    if X is None:
        return False
    if n == 0:
        return True
    a_norm = float(np.linalg.norm(A))
    res = float(np.linalg.norm(X @ X - A))
    if not np.isfinite(res) or res > RES_RTOL * a_norm:
        return False
    if a_norm == 0.0:
        return True
    mu = np.linalg.eigvals(X)
    if not np.all(np.isfinite(mu)):
        return False
    mu_scale = float(np.max(np.abs(mu)))
    if np.min(mu.real) < -EIG_TOL * mu_scale:
        return False
    return True
