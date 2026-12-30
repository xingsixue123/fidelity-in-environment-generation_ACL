import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix_a = np.asarray(problem["A"], dtype=float)
        matrix_b = np.asarray(problem["B"], dtype=float)
        candidate = np.asarray(solution["solution"], dtype=float)
    except Exception:
        return False

    try:
        if matrix_a.ndim != 2 or matrix_a.shape != matrix_b.shape or matrix_a.shape[0] != matrix_a.shape[1]:
            return False
        n = matrix_a.shape[0]
        if candidate.shape != (n, n):
            return False
        if not (np.isfinite(matrix_a).all() and np.isfinite(matrix_b).all() and np.isfinite(candidate).all()):
            return False
        if np.max(np.abs(candidate.T @ candidate - np.eye(n))) > 1e-6:
            return False
        _, singular_values, _ = np.linalg.svd(matrix_b @ matrix_a.T, full_matrices=False)
        optimal = np.linalg.norm(matrix_a, "fro") ** 2 + np.linalg.norm(matrix_b, "fro") ** 2 - 2.0 * np.sum(singular_values)
        objective = np.linalg.norm(candidate @ matrix_a - matrix_b, "fro") ** 2
        return objective <= optimal + 1e-6 * (1.0 + abs(optimal))
    except Exception:
        return False
