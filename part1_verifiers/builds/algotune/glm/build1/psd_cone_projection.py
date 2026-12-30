import numpy as np

from _validator_utils import finite_array, matrix_pair_close, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("X",)):
            return False
        A = finite_array(problem["A"])
        X = finite_array(solution["X"])
        if A is None or X is None or A.ndim != 2 or A.shape[0] != A.shape[1] or X.shape != A.shape:
            return False
        if not np.allclose(A, A.T, atol=1e-6, rtol=1e-6):
            return False
        if not np.allclose(X, X.T, atol=1e-5, rtol=1e-5):
            return False
        if np.min(np.linalg.eigvalsh(X)) < -1e-6 * max(1.0, np.max(np.abs(A))):
            return False
        eigenvalues, eigenvectors = np.linalg.eigh(A)
        expected = (eigenvectors * np.maximum(eigenvalues, 0.0)) @ eigenvectors.T
        return matrix_pair_close(X, expected, atol=1e-5, rtol=1e-5)
    except Exception:
        return False
