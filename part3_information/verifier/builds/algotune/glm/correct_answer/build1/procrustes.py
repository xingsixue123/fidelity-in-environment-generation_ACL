import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        matrix_a = np.asarray(problem["A"], dtype=float)
        matrix_b = np.asarray(problem["B"], dtype=float)
        if matrix_a.shape != matrix_b.shape or matrix_a.ndim != 2 or matrix_a.shape[0] != matrix_a.shape[1]:
            return False
        if not np.all(np.isfinite(matrix_a)) or not np.all(np.isfinite(matrix_b)):
            return False
        transform = np.asarray(solution["solution"], dtype=float)
        if transform.shape != matrix_a.shape or not np.all(np.isfinite(transform)):
            return False
        if not np.allclose(transform @ transform.T, np.eye(len(transform)), rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(transform.T @ transform, np.eye(len(transform)), rtol=1e-6, atol=1e-6):
            return False
        objective = float(np.linalg.norm(transform @ matrix_a - matrix_b, "fro") ** 2)
        optimal = float(np.linalg.norm(matrix_a, "fro") ** 2 + np.linalg.norm(matrix_b, "fro") ** 2 - 2.0 * np.sum(np.linalg.svd(matrix_b @ matrix_a.T, compute_uv=False)))
        return objective <= optimal + 1e-6 * max(1.0, optimal)
    except Exception:
        return False
