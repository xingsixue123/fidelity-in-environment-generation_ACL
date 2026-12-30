import numpy as np
from _validator_common import is_matrix, is_vector


def is_solution(problem, solution):
    try:
        if not isinstance(solution, tuple) or len(solution) != 2:
            return False
        problem = np.asarray(problem, dtype=float)
        if problem.ndim != 2 or problem.shape[0] != problem.shape[1] or not np.all(np.isfinite(problem)):
            return False
        size = problem.shape[0]
        eigenvalues, eigenvectors = solution
        if not is_vector(eigenvalues, size) or not is_matrix(eigenvectors, size, size):
            return False
        eigenvalues = np.asarray(eigenvalues, dtype=float)
        eigenvectors = np.asarray(eigenvectors, dtype=float)
        if not np.all(np.diff(eigenvalues) <= 1e-10):
            return False
        if np.max(np.abs(np.eye(size) - eigenvectors @ eigenvectors.T)) > 1e-6:
            return False
        residual = eigenvectors @ problem.T - eigenvalues[:, None] * eigenvectors
        return np.linalg.norm(residual) <= 1e-6 * max(1.0, np.linalg.norm(problem, "fro"))
    except Exception:
        return False
