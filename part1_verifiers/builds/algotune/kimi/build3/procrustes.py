import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix_a = np.asarray(problem["A"], dtype=float)
        matrix_b = np.asarray(problem["B"], dtype=float)
        orthogonal = np.asarray(solution["solution"], dtype=float)
        if matrix_a.ndim != 2 or matrix_a.shape != matrix_b.shape or orthogonal.shape != matrix_a.shape:
            return False
        if matrix_a.shape[0] != matrix_a.shape[1]:
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix_a, matrix_b, orthogonal)):
            return False
        n = matrix_a.shape[0]
        if not np.allclose(orthogonal.T @ orthogonal, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        singular_values = np.linalg.svd(matrix_b @ matrix_a.T, compute_uv=False)
        base = float(np.sum(matrix_a * matrix_a) + np.sum(matrix_b * matrix_b))
        optimum = max(0.0, base - 2.0 * float(np.sum(singular_values)))
        objective = float(np.sum((orthogonal @ matrix_a - matrix_b) ** 2))
        return bool(objective <= optimum + 2e-7 * max(1.0, base))
    except Exception:
        return False
