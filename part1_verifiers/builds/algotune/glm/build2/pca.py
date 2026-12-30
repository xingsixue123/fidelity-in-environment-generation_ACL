import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        components = int(problem["n_components"])
        V = np.asarray(solution, dtype=float)
        if data.ndim != 2 or V.shape != (components, data.shape[1]) or components <= 0 or components > min(data.shape):
            return False
        if not np.all(np.isfinite(V)) or not np.allclose(V @ V.T, np.eye(components), atol=2e-5, rtol=1e-5):
            return False
        centered = data - data.mean(axis=0)
        candidate = float(np.linalg.norm(centered @ V.T, ord="fro") ** 2)
        _, singular_values, _ = np.linalg.svd(centered, full_matrices=False)
        reference = float(np.sum(singular_values[:components] ** 2))
        return candidate >= reference - 1e-5 * (1.0 + abs(reference))
    except Exception:
        return False
