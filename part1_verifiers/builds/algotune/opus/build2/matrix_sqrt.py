"""Validator for the matrix_sqrt task.

Solution: {"sqrtm": {"X": X}} where X is the principal square root of A: X @ X = A and every eigenvalue
of X has non-negative real part (the principal root is the unique root with spectrum in the right
half plane when A has no eigenvalues on the closed negative real axis).  Entries may be complex numbers,
real numbers, or strings such as "1+2j".
"""
import numbers

import numpy as np

RESIDUAL_RTOL = 1e-7    # ||X X - A||_F <= RESIDUAL_RTOL * max(||A||_F, ||X||_F^2)
EIG_RTOL = 1e-7         # Re(eig(X)) >= -EIG_RTOL * ||X||_F


def _complex_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iufc":
        return a.astype(np.complex128)
    if kind in "OU":
        flat = a.ravel()
        out = np.empty(flat.shape, dtype=np.complex128)
        for i, e in enumerate(flat):
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Complex, np.number)):
                out[i] = complex(e)
            elif isinstance(e, str):
                try:
                    out[i] = complex(e.strip().replace(" ", ""))
                except Exception:
                    return None
            else:
                return None
        return out.reshape(a.shape)
    return None


def _check(problem, solution):
    A = _complex_array(problem["matrix"])
    if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "sqrtm" not in solution:
        return False
    inner = solution["sqrtm"]
    if not isinstance(inner, dict) or "X" not in inner:
        return False
    X = _complex_array(inner["X"])
    if X is None or X.shape != (n, n) or not np.all(np.isfinite(X)):
        return False
    if n == 0:
        return True

    normA = float(np.linalg.norm(A))
    normX = float(np.linalg.norm(X))
    res = float(np.linalg.norm(X @ X - A))
    if not (res <= RESIDUAL_RTOL * max(normA, normX * normX)):
        return False

    mu = np.linalg.eigvals(X)
    if not np.all(np.isfinite(mu)):
        return False
    if np.any(mu.real < -EIG_RTOL * normX):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
