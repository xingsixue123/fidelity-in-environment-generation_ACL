"""Validator for the matrix_sqrt task (principal square root of a complex matrix).

X must satisfy X @ X = A and all eigenvalues of X must have non-negative real part (principal branch).
For A without eigenvalues on the closed negative real axis (the generic case) these two conditions
characterise the principal square root uniquely, so no reference solve is needed.
Entries may be complex numbers, real numbers, or strings such as "1+2j".
"""
import numbers

import numpy as np

_RESID_TOL = 1e-8      # ||X X - A||_F / max(||A||_F, ||X||_F^2 / 1e3)  (see _check)
_PRINC_TOL = 1e-7      # min Re(eig(X)) >= -_PRINC_TOL * max |eig(X)|


def _parse_complex(e):
    if isinstance(e, numbers.Complex):          # includes int/float/complex and numpy scalars
        return complex(e)
    if isinstance(e, str):
        return complex(e.replace(" ", ""))
    raise ValueError("non-numeric entry")


def _as_complex_matrix(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "biufc":
        a = a.astype(np.complex128)
    elif a.dtype.kind in "OUS":
        if a.dtype.kind == "S":
            return None
        flat = [_parse_complex(e) for e in a.ravel()]
        a = np.array(flat, dtype=np.complex128).reshape(a.shape)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    A = _as_complex_matrix(problem["matrix"])
    if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "sqrtm" not in solution:
        return False
    inner = solution["sqrtm"]
    if not isinstance(inner, dict) or "X" not in inner:
        return False
    X = _as_complex_matrix(inner["X"])
    if X is None or X.shape != (n, n):
        return False
    if n == 0:
        return True

    normA = np.linalg.norm(A)
    if normA == 0.0:
        return bool(np.all(X == 0))
    # residual of X^2 = A.  Rounding errors of any square-root algorithm scale like eps*||X||^2, which can
    # exceed eps*||A|| for non-normal A, so the reference scale is allowed to grow with ||X||^2 (capped so
    # that inflating X cannot loosen the test by more than a factor 1e3).
    normX2 = np.linalg.norm(X) ** 2
    denom = max(normA, min(normX2, 1e3 * normA))
    if np.linalg.norm(X @ X - A) > _RESID_TOL * denom:
        return False
    # principal branch: eigenvalues of X in the closed right half-plane
    ev = np.linalg.eigvals(X)
    emax = float(np.max(np.abs(ev)))
    if np.min(ev.real) < -_PRINC_TOL * max(emax, np.finfo(float).tiny):
        return False
    return True
