import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["A"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]

        x = np.asarray(solution["X"], dtype=float)
        if x.shape != (n, n) or not np.all(np.isfinite(x)):
            return False

        scale = max(1.0, float(np.linalg.norm(matrix)))
        if np.linalg.norm(x - x.T) > 1e-6 * scale:
            return False

        symmetric = 0.5 * (matrix + matrix.T)
        eigenvalues, eigenvectors = np.linalg.eigh(symmetric)
        eigenvalues = np.maximum(eigenvalues, 0.0)
        expected = (eigenvectors * eigenvalues) @ eigenvectors.T
        expected = 0.5 * (expected + expected.T)
        if np.linalg.norm(x - expected) > 1e-5 * scale:
            return False
        return True
    except Exception:
        return False
