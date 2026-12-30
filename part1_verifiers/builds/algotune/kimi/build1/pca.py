import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["X"], dtype=float)
        components = np.asarray(solution, dtype=float)
        count = int(problem["n_components"])
        if matrix.ndim != 2 or components.shape != (count, matrix.shape[1]):
            return False
        if count < 0 or not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(components)):
            return False
        if not np.allclose(components @ components.T, np.eye(count), rtol=1e-7, atol=1e-8):
            return False
        centered = matrix - matrix.mean(axis=0)
        projected = centered @ components.T
        objective = float(np.sum(projected * projected))
        singular_values = np.linalg.svd(centered, compute_uv=False)
        optimal = float(np.sum(singular_values[:count] ** 2))
        return bool(objective >= optimal - 1e-8 - 1e-6 * max(1.0, optimal))
    except Exception:
        return False
