import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        components = int(problem["n_components"])
        u = np.asarray(solution["U"], dtype=float)
        singular_values = np.asarray(solution["S"], dtype=float)
        v = np.asarray(solution["V"], dtype=float)
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or components <= 0 or components > min(matrix.shape):
            return False
        if u.shape != (matrix.shape[0], components) or v.shape != (matrix.shape[1], components):
            return False
        if singular_values.shape != (components,):
            return False
        if not (np.isfinite(matrix).all() and np.isfinite(u).all() and np.isfinite(v).all() and np.isfinite(singular_values).all()):
            return False
        if np.any(singular_values < -1e-10):
            return False
        if np.max(np.abs(u.T @ u - np.eye(components))) > 1e-5:
            return False
        if np.max(np.abs(v.T @ v - np.eye(components))) > 1e-5:
            return False
        reconstruction = (u * singular_values[None, :]) @ v.T
        residual = np.linalg.norm(matrix - reconstruction)
        _, true_singular_values, _ = np.linalg.svd(matrix, full_matrices=False)
        optimal_residual = float(np.sqrt(np.sum(true_singular_values[components:] ** 2)))
        tolerance = 1e-8 * max(1.0, np.linalg.norm(matrix)) + 0.02 * optimal_residual
        return residual <= optimal_residual + tolerance
    except Exception:
        return False
