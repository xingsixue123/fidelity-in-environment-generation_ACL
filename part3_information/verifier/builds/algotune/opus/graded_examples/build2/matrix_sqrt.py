"""Validator for matrix_sqrt.

Solution {"sqrtm": {"X": n x n}} (complex or real numbers; complex numbers given as strings such as "1+2j" are
also parsed).  Checks: X finite, ||X @ X - A||_F <= 1e-7 * max(1, ||A||_F), and X is the PRINCIPAL root: every
eigenvalue of X has real part >= -1e-9 * max(1, ||X||_F) (for these matrices, which have no eigenvalues on the closed
negative real axis, that root is unique).
"""
import numpy as np

_RES_TOL = 1e-7
_EIG_TOL = 1e-9


def _cmat(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "US":
        if a.shape != (n, n):
            return None
        out = np.empty((n, n), dtype=complex)
        for idx, v in np.ndenumerate(a):
            if isinstance(v, (bool, np.bool_)) or v is None:
                return None
            if isinstance(v, (str, np.str_)):
                v = complex(v.replace(" ", ""))
            elif isinstance(v, (int, float, complex, np.number)):
                v = complex(v)
            else:
                return None
            out[idx] = v
        a = out
    elif a.dtype.kind not in "iufc":
        return None
    a = a.astype(complex)
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"]).astype(complex)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "sqrtm" not in solution:
        return False
    inner = solution["sqrtm"]
    if not isinstance(inner, dict) or "X" not in inner:
        return False
    X = _cmat(inner["X"], n)
    if X is None:
        return False
    if n == 0:
        return True
    res = np.linalg.norm(X @ X - A)
    if not res <= _RES_TOL * max(1.0, float(np.linalg.norm(A))):
        return False
    ev = np.linalg.eigvals(X)
    if np.min(ev.real) < -_EIG_TOL * max(1.0, float(np.linalg.norm(X))):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
