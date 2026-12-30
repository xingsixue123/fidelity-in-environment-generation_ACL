import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=complex)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or not isinstance(solution.get("sqrtm"), dict):
            return False
        X = np.asarray(solution["sqrtm"]["X"], dtype=complex)
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord="fro")))
        tol = 1e-5 * scale
        if np.linalg.norm(X @ X - A, ord="fro") > tol:
            return False
        ref = scipy.linalg.sqrtm(A, disp=False)
        if isinstance(ref, tuple):
            ref = ref[0]
        ref = np.asarray(ref, dtype=complex)
        if ref.shape != (n, n) or not np.all(np.isfinite(ref)):
            return False
        return np.linalg.norm(X - ref, ord="fro") <= tol
    except Exception:
        return False
