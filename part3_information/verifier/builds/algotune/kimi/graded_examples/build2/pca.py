import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        components = np.asarray(solution, dtype=float)
        count = int(problem["n_components"])
        if data.ndim != 2 or components.shape != (count, data.shape[1]):
            return False
        if count < 0 or count > min(data.shape) or not np.all(np.isfinite(data)) or not np.all(np.isfinite(components)):
            return False
        centered = data - np.mean(data, axis=0)
        if not np.allclose(components @ components.T, np.eye(count), rtol=2e-6, atol=2e-7):
            return False
        singular_values = np.linalg.svd(centered, full_matrices=False, compute_uv=False)
        optimal = float(np.sum(singular_values[:count] ** 2))
        projected = centered @ components.T
        variances = np.sum(projected * projected, axis=0)
        if np.any(np.diff(variances) > 2e-6 * max(1.0, optimal)):
            return False
        captured = float(np.sum(variances))
        return bool(captured >= optimal - 2e-6 * max(1.0, optimal))
    except BaseException:
        return False
