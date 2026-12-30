import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a_matrix = np.asarray(problem["A"], dtype=float)
        b_matrix = np.asarray(problem["B"], dtype=float)
        transform = np.asarray(solution["solution"], dtype=float)
        if a_matrix.ndim != 2 or a_matrix.shape != b_matrix.shape or transform.shape != a_matrix.shape:
            return False
        if a_matrix.shape[0] != a_matrix.shape[1]:
            return False
        if not all(np.all(np.isfinite(array)) for array in (a_matrix, b_matrix, transform)):
            return False
        size = a_matrix.shape[0]
        if not np.allclose(transform.T @ transform, np.eye(size), rtol=1e-8, atol=1e-9):
            return False
        singular_values = np.linalg.svd(b_matrix @ a_matrix.T, compute_uv=False)
        optimal = float(np.sum(a_matrix * a_matrix) + np.sum(b_matrix * b_matrix) - 2 * np.sum(singular_values))
        residual = transform @ a_matrix - b_matrix
        objective = float(np.sum(residual * residual))
        scale = max(1.0, float(np.sum(a_matrix * a_matrix) + np.sum(b_matrix * b_matrix)))
        return bool(objective <= max(0.0, optimal) + 1e-8 * scale)
    except Exception:
        return False
