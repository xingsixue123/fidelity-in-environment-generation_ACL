import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        rank = int(problem["n_components"])
        V = np.asarray(solution, dtype=float)
        if data.ndim != 2 or rank <= 0 or rank > min(data.shape) or V.shape != (rank, data.shape[1]):
            return False
        if not np.all(np.isfinite(data)) or not np.all(np.isfinite(V)):
            return False
        if not np.allclose(V @ V.T, np.eye(rank), rtol=1e-6, atol=1e-7):
            return False
        centered = data - data.mean(axis=0)
        _, singular_values, _ = np.linalg.svd(centered, full_matrices=False)
        achieved = np.linalg.norm(centered @ V.T, ord="fro") ** 2
        optimal = float(np.sum(singular_values[:rank] ** 2))
        scale = 1.0 + optimal
        return abs(achieved - optimal) <= 1e-5 * scale
    except Exception:
        return False
