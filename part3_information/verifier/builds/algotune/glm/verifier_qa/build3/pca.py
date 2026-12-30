import numbers

import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        k = problem["n_components"]
        if not isinstance(k, (int, np.integer)) or isinstance(k, bool) or k <= 0 or data.ndim != 2:
            return False
        components = np.asarray(solution, dtype=float)
        n = data.shape[1]
        if components.shape != (int(k), n) or not np.all(np.isfinite(components)):
            return False
        if np.any(np.abs(np.linalg.norm(components, axis=1) - 1.0) > 1e-4) or np.max(np.abs(components @ components.T - np.eye(int(k)))) > 1e-4:
            return False
        centered = data - data.mean(axis=0)
        _, singular_values, vt = np.linalg.svd(centered, full_matrices=False)
        if int(k) > len(singular_values):
            return False
        reference = vt[:int(k)]
        aligned = all(abs(float(np.dot(row, reference_row))) >= 1.0 - 1e-4 for row, reference_row in zip(components, reference))
        projected_variance = float(np.linalg.norm(centered @ components.T, "fro") ** 2)
        optimal_variance = float(np.sum(singular_values[:int(k)] ** 2))
        return aligned or projected_variance >= optimal_variance - 1e-4 * (1.0 + abs(optimal_variance))
    except Exception:
        return False
