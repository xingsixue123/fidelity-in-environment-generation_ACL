import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        components = np.asarray(solution, dtype=float)
        count = int(problem["n_components"])
        if data.ndim != 2 or components.shape != (count, data.shape[1]):
            return False
        if count < 1 or not np.all(np.isfinite(components)):
            return False
        if not np.allclose(components @ components.T, np.eye(count), rtol=1e-5, atol=1e-6):
            return False
        centered = data - np.mean(data, axis=0)
        singular_values = np.linalg.svd(centered, compute_uv=False)
        optimum = float(np.sum(singular_values[:count] ** 2))
        captured = float(np.linalg.norm(centered @ components.T, ord="fro") ** 2)
        return bool(captured >= optimum - 1e-5 * max(1.0, optimum))
    except Exception:
        return False
