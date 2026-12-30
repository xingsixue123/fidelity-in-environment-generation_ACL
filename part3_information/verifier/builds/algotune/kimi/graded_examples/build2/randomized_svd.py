import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        left = np.asarray(solution["U"], dtype=float)
        singular_values = np.asarray(solution["S"], dtype=float)
        right = np.asarray(solution["V"], dtype=float)
        if matrix.ndim != 2:
            return False
        rows, columns = matrix.shape
        count = int(problem["n_components"])
        if left.shape != (rows, count) or singular_values.shape != (count,) or right.shape != (columns, count):
            return False
        if count < 1 or count > min(rows, columns):
            return False
        if not all(np.all(np.isfinite(value)) for value in (matrix, left, singular_values, right)):
            return False
        if np.any(singular_values < -1e-8) or np.any(np.diff(singular_values) > 1e-6 * max(1.0, float(singular_values[0]))):
            return False
        if not np.allclose(left.T @ left, np.eye(count), rtol=2e-4, atol=2e-5):
            return False
        if not np.allclose(right.T @ right, np.eye(count), rtol=2e-4, atol=2e-5):
            return False
        reconstruction = (left * singular_values) @ right.T
        candidate_error = float(np.linalg.norm(matrix - reconstruction, ord="fro"))
        exact_values = np.linalg.svd(matrix, full_matrices=False, compute_uv=False)
        optimal_error = float(np.linalg.norm(exact_values[count:]))
        matrix_norm = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        return bool(candidate_error <= optimal_error + 0.1 * matrix_norm + 2e-5)
    except BaseException:
        return False
