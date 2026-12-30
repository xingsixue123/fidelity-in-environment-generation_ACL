import numpy as np


def is_solution(problem, solution):
    try:
        x = np.asarray(problem["X"], dtype=float)
        k = int(problem["n_components"])
        components = np.asarray(solution, dtype=float)
        if components.shape != (k, x.shape[1]):
            return False
        if not np.all(np.isfinite(components)):
            return False
        if not np.allclose(components @ components.T, np.eye(k), atol=1e-7, rtol=1e-7):
            return False
        centered = x - x.mean(axis=0)
        _, s, vt = np.linalg.svd(centered, full_matrices=False)
        reference = vt[:k]
        candidate = np.linalg.norm(centered @ components.T, "fro") ** 2
        optimal = np.linalg.norm(centered @ reference.T, "fro") ** 2
        return candidate >= optimal - 1e-6 * max(1, abs(optimal))
    except Exception:
        return False

