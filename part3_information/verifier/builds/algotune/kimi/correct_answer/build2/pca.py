import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if np.iscomplexobj(solution):
            return False
        data = np.asarray(problem["X"], dtype=float)
        components = np.asarray(solution, dtype=float)
        count = int(problem["n_components"])
        if data.ndim != 2 or components.shape != (count, data.shape[1]):
            return False
        if not np.all(np.isfinite(components)):
            return False
        if np.max(np.abs(components @ components.T - np.eye(count)), initial=0.0) > 1e-6:
            return False
        centered = data - data.mean(axis=0)
        singular_values = np.linalg.svd(centered, compute_uv=False)
        optimum = float(np.sum(singular_values[:count] ** 2))
        objective = float(np.linalg.norm(centered @ components.T, ord="fro") ** 2)
        return objective >= optimum - 1e-6 * max(1.0, optimum)
    except Exception:
        return False
