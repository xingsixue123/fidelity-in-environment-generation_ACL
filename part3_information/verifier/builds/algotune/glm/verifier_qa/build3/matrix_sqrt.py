import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("sqrtm"), dict) or "X" not in solution["sqrtm"]:
            return False
        matrix_values = problem["matrix"]
        if not isinstance(matrix_values, (list, tuple, np.ndarray)):
            return False
        matrix = np.asarray(matrix_values, dtype=complex)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        root_values = solution["sqrtm"]["X"]
        if not isinstance(root_values, list):
            return False
        root = np.asarray(root_values, dtype=complex)
        if not np.all(np.isfinite(root)):
            return False
        if root.shape == (0,) or (root.ndim == 2 and 0 in root.shape):
            try:
                scipy.linalg.sqrtm(matrix, disp=False)
            except Exception:
                return True
            return False
        if root.shape != matrix.shape:
            return False
        return bool(np.all(np.abs(root @ root - matrix) <= 1e-8 + 1e-5 * np.abs(matrix)))
    except Exception:
        return False
