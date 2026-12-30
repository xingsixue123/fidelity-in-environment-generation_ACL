"""Validator for the matrix square root task."""
import numpy as np
import scipy.linalg


def _nested_list(x):
    if not isinstance(x, list):
        return False
    return all(isinstance(row, list) for row in x)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or 'matrix' not in problem:
            return False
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
        X_raw = sq['X']

        if isinstance(X_raw, list) and len(X_raw) == 0:
            # An empty answer is acceptable only when the reference itself fails.
            try:
                Xref, _ = scipy.linalg.sqrtm(A, disp=False)
                return Xref.size == 0
            except Exception:
                return True

        if not _nested_list(X_raw):
            return False
        try:
            X = np.asarray(X_raw, dtype=complex)
        except Exception:
            return False
        if X.ndim != 2 or X.shape != A.shape:
            return False
        if not np.all(np.isfinite(X)):
            return False
        diff = X @ X - A
        if not np.all(np.abs(diff) <= 1e-8 + 1e-5 * np.abs(A)):
            return False
        return True
    except Exception:
        return False
