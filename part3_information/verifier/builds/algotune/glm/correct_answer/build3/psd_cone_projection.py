import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["A"], dtype=float)
        candidate = np.asarray(solution["X"], dtype=float)
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or candidate.shape != matrix.shape:
            return False
        if not (np.isfinite(matrix).all() and np.isfinite(candidate).all()):
            return False
        if np.max(np.abs(candidate - candidate.T)) > 1e-7 * (1.0 + np.linalg.norm(candidate)):
            return False
        if np.min(np.linalg.eigvalsh(0.5 * (candidate + candidate.T))) < -1e-7 * (1.0 + np.linalg.norm(candidate, ord=2)):
            return False
        symmetric = 0.5 * (matrix + matrix.T)
        values, vectors = np.linalg.eigh(symmetric)
        reference = (vectors * np.maximum(values, 0.0)) @ vectors.T
        return np.allclose(candidate, reference, rtol=1e-6, atol=1e-7 * (1.0 + np.linalg.norm(matrix)))
    except Exception:
        return False
