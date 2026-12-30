import numpy as np

from _validator_utils import finite_array, matrix_pair_close


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, tuple) or len(solution) != 2:
            return False
        matrix = finite_array(problem)
        if matrix is None or matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        size = matrix.shape[0]
        eigenvalues = finite_array(solution[0])
        eigenvectors = finite_array(solution[1])
        if eigenvalues is None or eigenvectors is None:
            return False
        if eigenvalues.shape != (size,) or eigenvectors.shape != (size, size):
            return False
        if np.any(np.diff(eigenvalues) > 1e-8 * np.maximum(1.0, np.max(np.abs(eigenvalues)))):
            return False
        if not matrix_pair_close(eigenvectors @ eigenvectors.T, np.eye(size), atol=1e-5, rtol=1e-5):
            return False
        reconstruction = eigenvectors.T @ (eigenvectors * eigenvalues[:, None])
        return matrix_pair_close(reconstruction, matrix, atol=1e-5, rtol=1e-5)
    except Exception:
        return False

