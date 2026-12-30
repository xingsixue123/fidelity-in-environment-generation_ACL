"""Validator for the matrix_sqrt task.

Accepted: {"sqrtm": {"X": X}} with X an n x n finite complex matrix (complex numbers, real numbers, or strings
such as "1+2j") such that
  * X @ X = A:            ||X X - A||_F <= 1e-8 * ||A||_F
  * X is the PRINCIPAL root: every eigenvalue of X has real part >= -1e-8 * max|eig(X)|
(for a nonsingular A without eigenvalues on the closed negative real axis this identifies the unique principal
square root; a non-principal root has an eigenvalue -sqrt(lambda) with clearly negative real part).
"""
import numpy as np

RES_TOL = 1e-8
EIG_TOL = 1e-8


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _complex_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "US":
        a = np.vectorize(lambda s: complex(str(s).replace(" ", "")), otypes=[np.complex128])(a)
    elif a.dtype.kind == "O":
        flat = [complex(v.replace(" ", "")) if isinstance(v, str) else complex(v) for v in a.ravel()]
        a = np.array(flat, dtype=np.complex128).reshape(a.shape)
    if a.dtype.kind not in "biufc":
        return None
    a = a.astype(np.complex128)
    if not np.all(np.isfinite(a)):
        return None
    return a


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
    if X is None or X.shape != (n, n):
        return False
    if n == 0:
        return True
    normA = float(np.linalg.norm(A))
    res = float(np.linalg.norm(X @ X - A))
    if not np.isfinite(res) or res > RES_TOL * max(normA, 1e-300):
        return False
    mu = np.linalg.eigvals(X)
    if not np.all(np.isfinite(mu)):
        return False
    scale = float(np.max(np.abs(mu)))
    if np.min(mu.real) < -EIG_TOL * max(scale, 1e-300):
        return False
    return True
