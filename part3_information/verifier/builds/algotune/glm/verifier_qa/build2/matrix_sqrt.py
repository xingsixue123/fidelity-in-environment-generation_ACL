import numpy as np
from _validator_common import is_matrix


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        A = np.asarray(problem["matrix"], dtype=np.complex128)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        X = solution.get("sqrtm")
        if not isinstance(X, dict):
            return False
        empty = X.get("X")
        if (isinstance(empty, list) or (isinstance(empty, np.ndarray) and type(empty) is np.ndarray)) and len(empty) == 0:
            try:
                import scipy.linalg
                scipy.linalg.sqrtm(A, disp=False)
            except Exception:
                return True
            return False
        if not is_matrix(X.get("X"), A.shape[0], A.shape[1], "complex"):
            return False
        X = np.asarray(X["X"], dtype=np.complex128)
        if not np.allclose(X @ X, A, rtol=1e-5, atol=1e-8):
            return False
        return True
    except Exception:
        return False
