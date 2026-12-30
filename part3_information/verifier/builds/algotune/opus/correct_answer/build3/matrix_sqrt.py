"""Validator for the matrix_sqrt task.

X must satisfy X @ X = A (small relative residual) and be the *principal* square root:
all eigenvalues of X have non-negative real part.  For a matrix A with no eigenvalues on
the closed negative real axis this characterises the principal root uniquely, so no
comparison with a particular reference implementation is needed.  Entries may be given
as complex numbers, real numbers, or strings such as "1+2j".
"""
import numpy as np


def _parse_complex_matrix(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind in "iufc":
        a = np.array(a0, dtype=np.complex128)
    elif a0.dtype.kind in "USO":
        if a0.shape != (n, n):
            return None
        flat = []
        for v in a0.ravel().tolist():
            if isinstance(v, bytes):
                v = v.decode()
            if isinstance(v, str):
                v = complex(v.strip().replace(" ", ""))
            elif isinstance(v, bool) or v is None:
                return None
            elif isinstance(v, (int, float, complex, np.number)):
                v = complex(v)
            else:
                return None
            flat.append(v)
        a = np.array(flat, dtype=np.complex128).reshape(n, n)
    else:
        return None
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"])
    if A.dtype.kind in "USO":
        A = _parse_complex_matrix(A, A.shape[0])
        if A is None:
            return False
    A = np.array(A, dtype=np.complex128)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "sqrtm" not in solution:
        return False
    inner = solution["sqrtm"]
    if not isinstance(inner, dict) or "X" not in inner:
        return False
    X = _parse_complex_matrix(inner["X"], n)
    if X is None:
        return False
    if n == 0:
        return True
    normA = max(np.linalg.norm(A), 1e-300)
    normX = np.linalg.norm(X)
    # X @ X = A: residual relative to ||X||^2 (backward-error style) and to ||A||.
    res = np.linalg.norm(X @ X - A)
    if not np.isfinite(res):
        return False
    if res > 1e-8 * max(normA, normX * normX):
        return False
    if res > 1e-6 * normA:
        return False
    # Principal branch: eigenvalues of X in the closed right half-plane.
    mu = np.linalg.eigvals(X)
    if not np.all(np.isfinite(mu)):
        return False
    if np.min(mu.real) < -1e-7 * max(normX, 1e-300):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
