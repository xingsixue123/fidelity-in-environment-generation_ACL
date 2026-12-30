import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        A = np.asarray(problem["A"], dtype=float)
        X = np.asarray(solution["X"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or X.shape != A.shape:
            return False
        if not np.all(np.isfinite(A)) or not np.all(np.isfinite(X)):
            return False
        if not np.allclose(A, A.T, rtol=1e-7, atol=1e-9) or not np.allclose(X, X.T, rtol=1e-6, atol=1e-8):
            return False
        eigenvalues, eigenvectors = np.linalg.eigh(A)
        expected = (eigenvectors * np.maximum(eigenvalues, 0.0)) @ eigenvectors.T
        tolerance = 1e-6 * (1.0 + np.linalg.norm(expected))
        return np.linalg.norm(X - expected) <= tolerance
    except Exception:
        return False
