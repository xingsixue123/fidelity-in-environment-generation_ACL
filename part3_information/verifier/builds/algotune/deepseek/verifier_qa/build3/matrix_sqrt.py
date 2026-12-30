import numpy as np
import scipy.linalg


def _reference_ok(A):
    try:
        X, _ = scipy.linalg.sqrtm(A, disp=False)
        return bool(np.all(np.isfinite(X)))
    except Exception:
        return False


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=complex)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        if not np.all(np.isfinite(A)):
            return False

        if not isinstance(solution, dict) or 'sqrtm' not in solution:
            return False
        sq = solution['sqrtm']
        if not isinstance(sq, dict) or 'X' not in sq:
            return False
        x_raw = sq['X']
        # The returned matrix must be a nested list.
        if not isinstance(x_raw, list):
            return False
        if len(x_raw) == 0:
            return not _reference_ok(A)
        if not all(isinstance(row, list) for row in x_raw):
            return False

        try:
            X = np.asarray(x_raw, dtype=complex)
        except Exception:
            return False
        if X.shape != A.shape:
            return False
        if not np.all(np.isfinite(X)):
            return False

        if not np.allclose(X @ X, A, rtol=1e-5, atol=1e-8):
            return False
        return True
    except Exception:
        return False
