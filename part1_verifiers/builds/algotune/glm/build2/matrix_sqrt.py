import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=complex)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        X = np.asarray(solution["sqrtm"]["X"], dtype=complex)
        if X.shape != A.shape or not np.all(np.isfinite(X)):
            return False
        reference = scipy.linalg.sqrtm(A, disp=False)[0]
        scale = max(1.0, float(np.linalg.norm(A, ord=2)))
        return bool(np.linalg.norm(X - reference, ord=2) <= 1e-5 * scale and np.linalg.norm(X @ X - A, ord=2) <= 1e-5 * scale)
    except Exception:
        return False
