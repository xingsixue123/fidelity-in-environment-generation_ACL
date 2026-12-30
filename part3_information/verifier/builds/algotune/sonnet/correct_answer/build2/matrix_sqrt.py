import numpy as np


def _complex_matrix(x):
    """ndarray / nested lists of numbers (or strings like '1+2j') -> complex128 2-D array."""
    try:
        if x is None or isinstance(x, (dict, bytes)):
            return None
        a = np.asarray(x)
        if a.dtype.kind in "US" or a.dtype == object:
            flat = [complex(str(v).replace(" ", "")) if isinstance(v, (str, np.str_)) else complex(v)
                    for v in a.ravel().tolist()]
            a = np.array(flat, dtype=np.complex128).reshape(a.shape)
        elif a.dtype.kind in "iufc":
            a = a.astype(np.complex128)
        else:
            return None
        if a.ndim != 2 or not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = _complex_matrix(problem["matrix"])
        if A is None or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "sqrtm" not in solution:
            return False
        sq = solution["sqrtm"]
        if not isinstance(sq, dict) or "X" not in sq:
            return False
        X = _complex_matrix(sq["X"])
        if X is None or X.shape != (n, n):
            return False
        if n == 0:
            return True
        normA = float(np.linalg.norm(A))
        # X @ X = A
        res = float(np.linalg.norm(X @ X - A))
        if res > 1e-8 * max(normA, 1e-300) + 1e-12:
            return False
        # principal square root: all eigenvalues of X have non-negative real part
        ev = np.linalg.eigvals(X)
        if not np.all(np.isfinite(ev)):
            return False
        tol = 1e-7 * max(1.0, float(np.max(np.abs(ev))))
        if np.min(ev.real) < -tol:
            return False
        return True
    except Exception:
        return False
