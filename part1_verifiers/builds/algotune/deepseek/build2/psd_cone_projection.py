import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem["A"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        X = np.asarray(solution.get("X"), dtype=float)
        if X.shape != A.shape or not np.all(np.isfinite(X)):
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord=2)))
        tol = 1e-7 * scale
        if not np.allclose(X, X.T, rtol=0.0, atol=tol):
            return False
        if np.min(np.linalg.eigvalsh((X + X.T) / 2.0)) < -tol:
            return False

        symmetric_A = (A + A.T) / 2.0
        eigenvalues, eigenvectors = np.linalg.eigh(symmetric_A)
        expected = (eigenvectors * np.maximum(eigenvalues, 0.0)) @ eigenvectors.T
        return bool(np.allclose(X, expected, rtol=1e-6, atol=1e-7 * scale))
    except Exception:
        return False
