import numpy as np


def is_solution(problem, solution):
    try:
        eigenvalues, eigenvectors = solution
        matrix = np.asarray(problem, dtype=float)
        eigenvalues = np.asarray(eigenvalues, dtype=float)
        eigenvectors = np.asarray(eigenvectors, dtype=float)
        if eigenvectors.shape != matrix.shape:
            return False
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or eigenvalues.shape != (matrix.shape[0],):
            return False
        if not np.all(np.isfinite(eigenvalues)) or not np.all(np.isfinite(eigenvectors)):
            return False
        if np.any(eigenvalues[:-1] < eigenvalues[1:]):
            return False
        if not np.allclose(eigenvectors.T @ eigenvectors, np.eye(matrix.shape[0]), atol=1e-7, rtol=1e-7):
            return False
        expected = np.linalg.eigvalsh(matrix)
        if not np.allclose(eigenvalues, expected[::-1], atol=1e-7, rtol=1e-7):
            return False
        for index, eigenvalue in enumerate(eigenvalues):
            residual = matrix @ eigenvectors[index] - eigenvalue * eigenvectors[index]
            if not np.allclose(residual, 0, atol=1e-7, rtol=1e-7):
                return False
        return True
    except Exception:
        return False

