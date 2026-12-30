import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        k = problem["n_components"]
        if matrix.ndim != 2 or not np.all(np.isfinite(matrix)):
            return False
        if isinstance(k, bool) or int(k) != k or not 1 <= int(k) <= min(matrix.shape):
            return False
        k = int(k)
        left = np.asarray(solution["U"], dtype=float)
        values = np.asarray(solution["S"], dtype=float)
        right = np.asarray(solution["V"], dtype=float)
        if left.shape != (matrix.shape[0], k) or values.shape != (k,) or right.shape != (matrix.shape[1], k):
            return False
        if not (np.all(np.isfinite(left)) and np.all(np.isfinite(values)) and np.all(np.isfinite(right))):
            return False
        if np.any(values < -1e-8) or np.any(values[:-1] < values[1:] - 1e-7):
            return False
        if not np.allclose(left.T @ left, np.eye(k), rtol=1e-5, atol=1e-5):
            return False
        if not np.allclose(right.T @ right, np.eye(k), rtol=1e-5, atol=1e-5):
            return False
        _, exact_values, vt = np.linalg.svd(matrix, full_matrices=False)
        singular_tolerance = 0.05 * np.maximum(1.0, np.abs(exact_values[:k]))
        if np.any(np.abs(values - exact_values[:k]) > singular_tolerance):
            return False
        reconstruction = left @ np.diag(values) @ right.T
        residual = float(np.linalg.norm(matrix - reconstruction, "fro"))
        optimal_residual = float(np.linalg.norm(matrix - (vt[:k].T @ np.diag(exact_values[:k]) @ vt[:k]), "fro"))
        matrix_norm = max(1.0, float(np.linalg.norm(matrix, "fro")))
        return residual <= 1.1 * optimal_residual + 0.05 * matrix_norm
    except Exception:
        return False
