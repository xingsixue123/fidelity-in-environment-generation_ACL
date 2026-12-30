import numpy as np

from _validator_utils import matrix_pair_close, numeric_array, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("sqrtm",)):
            return False
        if not valid_mapping_keys(solution["sqrtm"], ("X",)):
            return False
        matrix = numeric_array(problem["matrix"], dtype=complex)
        root = numeric_array(solution["sqrtm"]["X"], dtype=complex)
        if matrix is None or root is None or matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or root.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(root)):
            return False
        if not matrix_pair_close(root @ root, matrix, atol=1e-6, rtol=1e-6):
            return False
        eigenvalues = np.linalg.eigvals(root)
        return bool(np.all(eigenvalues.real > -1e-6 * np.maximum(1.0, np.max(np.abs(eigenvalues)))))
    except Exception:
        return False

