"""Validator for matrix_sqrt.

solution["sqrtm"]["X"] is an n x n array of complex numbers (python complex, numpy complex, reals, or strings such as
"1+2j").  Accepted iff  ||X X - A||_F <= 1e-8 ||A||_F  and X is the principal root, i.e. every eigenvalue of X has real part
>= -1e-9*max(1,||X||) (for A without eigenvalues on the closed negative real axis the root with this property is unique).
"""
import numpy as np


def _parse_complex_matrix(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype.kind in "biuf":
        a = a.astype(complex)
    elif a.dtype.kind == "c":
        pass
    elif a.dtype.kind in "USO":
        flat = a.reshape(-1).tolist()
        out = np.empty(len(flat), dtype=complex)
        for i, v in enumerate(flat):
            if isinstance(v, (bool, np.bool_)):
                raise ValueError
            if isinstance(v, bytes):
                v = v.decode()
            if isinstance(v, str):
                out[i] = complex(v.strip().replace(" ", ""))
            elif isinstance(v, (int, float, complex, np.number)):
                out[i] = complex(v)
            else:
                raise ValueError
        a = out.reshape(a.shape)
    else:
        raise ValueError
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=complex)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "sqrtm" not in solution:
        return False
    sq = solution["sqrtm"]
    if not isinstance(sq, dict) or "X" not in sq:
        return False
    X = _parse_complex_matrix(sq["X"], n)
    na = float(np.linalg.norm(A))
    if np.linalg.norm(X @ X - A) > 1e-8 * max(na, 1e-300):
        return False
    ev = np.linalg.eigvals(X)
    if np.min(ev.real) < -1e-9 * max(1.0, float(np.linalg.norm(X, 2))):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):  # multi-threaded BLAS/LAPACK is pathologically slow for these sizes
            return bool(_check(problem, solution))
    except Exception:
        return False
