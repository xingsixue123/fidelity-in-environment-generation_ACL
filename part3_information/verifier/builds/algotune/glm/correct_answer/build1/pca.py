import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        data = np.asarray(problem["X"], dtype=float)
        k = problem["n_components"]
        if data.ndim != 2 or len(data) == 0 or not np.all(np.isfinite(data)):
            return False
        if isinstance(k, bool) or int(k) != k or not 1 <= int(k) <= data.shape[1]:
            return False
        k = int(k)
        components = np.asarray(solution, dtype=float)
        if components.shape != (k, data.shape[1]) or not np.all(np.isfinite(components)):
            return False
        if not np.allclose(components @ components.T, np.eye(k), rtol=1e-6, atol=1e-6):
            return False
        centered = data - data.mean(axis=0)
        captured = float(np.sum((centered @ components.T) ** 2))
        _, singular_values, _ = np.linalg.svd(centered, full_matrices=False)
        optimal = float(np.sum(singular_values[:k] ** 2))
        return captured >= optimal - 1e-6 * max(1.0, optimal)
    except Exception:
        return False
