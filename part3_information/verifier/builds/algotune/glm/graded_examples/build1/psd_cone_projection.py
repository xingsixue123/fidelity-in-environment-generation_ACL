import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        X = np.asarray(solution["X"], dtype=float)
        n = A.shape[0]
        if A.ndim != 2 or A.shape != (n, n) or X.shape != (n, n):
            return False
        if not np.all(np.isfinite(A)) or not np.all(np.isfinite(X)):
            return False
        if np.max(np.abs(X - X.T)) > 1e-7 * max(1, np.max(np.abs(X))):
            return False
        eigenvalues, eigenvectors = np.linalg.eigh((A + A.T) / 2)
        expected = (eigenvectors * np.maximum(eigenvalues, 0)) @ eigenvectors.T
        return bool(np.max(np.abs(expected - X)) <= 1e-8 * max(1, np.max(np.abs(A))))
    except Exception:
        return False
