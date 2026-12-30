import numpy as np


def is_solution(problem, solution):
    try:
        matrix = np.asarray(problem["A"], dtype=float)
        projected = np.asarray(solution["X"], dtype=float)
        if projected.shape != matrix.shape or not np.all(np.isfinite(projected)):
            return False
        if not np.allclose(projected, projected.T, atol=1e-7):
            return False
        if np.linalg.eigvalsh(projected).min() < -1e-7:
            return False
        symmetric = 0.5 * (matrix + matrix.T)
        eigenvalues, eigenvectors = np.linalg.eigh(symmetric)
        expected = (eigenvectors * np.maximum(eigenvalues, 0)) @ eigenvectors.T
        return np.allclose(projected, expected, atol=1e-7, rtol=1e-7)
    except Exception:
        return False

