import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not np.all(np.isfinite(A)):
            return False

        if not isinstance(solution, dict) or 'X' not in solution:
            return False
        X = np.asarray(solution['X'], dtype=float)
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False

        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
            return False
        sym = 0.5 * (X + X.T)
        try:
            min_eig = float(np.min(np.linalg.eigvalsh(sym)))
        except Exception:
            return False
        if min_eig < -1e-5:
            return False

        obj = float(np.sum((A - X) ** 2))

        try:
            eigvals = np.linalg.eigvalsh(0.5 * (A + A.T))
        except Exception:
            return False
        ref_obj = float(np.sum(np.minimum(eigvals, 0.0) ** 2))
        if abs(obj - ref_obj) > 1e-8 + 1e-5 * abs(ref_obj):
            return False
        return True
    except Exception:
        return False
