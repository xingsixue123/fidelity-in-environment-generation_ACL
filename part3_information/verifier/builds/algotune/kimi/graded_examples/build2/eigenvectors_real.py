import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        eigenvalues = np.asarray(solution[0], dtype=float)
        eigenvectors = np.asarray(solution[1], dtype=float)
        size = matrix.shape[0]
        if eigenvalues.shape != (size,) or eigenvectors.shape != (size, size):
            return False
        if not np.all(np.isfinite(eigenvalues)) or not np.all(np.isfinite(eigenvectors)):
            return False
        if np.any(np.diff(eigenvalues) > 1e-8 * (1.0 + np.abs(eigenvalues[:-1]))):
            return False
        expected = np.linalg.eigvalsh(matrix)[::-1]
        scale = max(1.0, float(np.max(np.abs(expected), initial=0.0)))
        if not np.allclose(eigenvectors @ eigenvectors.T, np.eye(size), rtol=1e-6, atol=1e-7):
            return False
        residual = eigenvectors @ matrix.T - eigenvalues[:, None] * eigenvectors
        if not np.allclose(residual, 0.0, rtol=1e-6, atol=2e-6 * scale):
            return False
        return bool(np.allclose(eigenvalues, expected, rtol=2e-6, atol=2e-7 * scale))
    except BaseException:
        return False
