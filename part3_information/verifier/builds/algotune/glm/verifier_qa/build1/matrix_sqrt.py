import numpy as np
import scipy.linalg


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("sqrtm"), dict):
            return False
        A = np.asarray(problem["matrix"], dtype=complex)
        n = A.shape[0]
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.isfinite(A).all():
            return False
        X_nested = solution["sqrtm"].get("X")
        if not isinstance(X_nested, list):
            return False
        X = np.asarray(X_nested, dtype=complex)
        if len(X_nested) == 0:
            try:
                scipy.linalg.sqrtm(A, disp=False)
                return False
            except Exception:
                return True
        if X.shape != (n, n) or not np.isfinite(X).all():
            return False
        product = X @ X
        return bool(np.allclose(product, A, rtol=1e-5, atol=1e-8))
    except Exception:
        return False
