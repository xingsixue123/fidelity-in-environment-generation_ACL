"""Validator for matrix_sqrt (principal square root of a complex matrix).

Accepted iff solution["sqrtm"]["X"] is an n x n matrix of finite complex numbers (numeric, or strings such as
"1+2j" as in the description's example) with ||X @ X - A||_F <= 1e-8 ||A||_F and every eigenvalue of X having real
part >= -1e-9 * max(1, max|eig(X)|) (principal branch).
"""
import numpy as np

_RES_TOL = 1e-8
_EIG_TOL = 1e-9


def _to_complex_matrix(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.shape != (n, n):
        return None
    if a.dtype.kind in "iufc":
        a = a.astype(np.complex128)
    elif a.dtype.kind in "UO":
        flat = []
        for v in a.ravel().tolist():
            if isinstance(v, str):
                v = complex(v.strip().replace(" ", ""))
            elif isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, complex, np.number)):
                return None
            flat.append(complex(v))
        a = np.array(flat, dtype=np.complex128).reshape(n, n)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.complex128)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "sqrtm" not in solution:
        return False
    inner = solution["sqrtm"]
    if not isinstance(inner, dict) or "X" not in inner:
        return False
    X = _to_complex_matrix(inner["X"], n)
    if X is None:
        return False
    if n == 0:
        return True
    normA = np.linalg.norm(A)
    if np.linalg.norm(X @ X - A) > _RES_TOL * max(normA, 1e-300):
        return False
    ev = np.linalg.eigvals(X)
    scale = max(1.0, float(np.max(np.abs(ev))))
    return bool(np.all(ev.real >= -_EIG_TOL * scale))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
