import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["X"], dtype=float)
        components = int(problem["n_components"])
        vectors = np.asarray(solution, dtype=float)
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or vectors.ndim != 2 or vectors.shape != (components, matrix.shape[1]):
            return False
        if components <= 0 or components > matrix.shape[1] or not np.isfinite(matrix).all():
            return False
        if not np.isfinite(vectors).all():
            return False
        if np.max(np.abs(vectors @ vectors.T - np.eye(components))) > 1e-6:
            return False
        centered = matrix - matrix.mean(axis=0)
        singular_values = np.linalg.svd(centered, compute_uv=False)
        optimal = float(np.sum(singular_values[:components] ** 2))
        captured = float(np.linalg.norm(centered @ vectors.T, ord="fro") ** 2)
        return captured >= optimal - 1e-6 * (1.0 + optimal)
    except Exception:
        return False
