import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["n_components"])
        if X.ndim != 2 or len(X) == 0 or k < 1 or not np.all(np.isfinite(X)):
            return False
        V = np.asarray(solution, dtype=float)
        if V.shape != (k, X.shape[1]) or not np.all(np.isfinite(V)):
            return False
        if not np.allclose(V @ V.T, np.eye(k), rtol=1e-6, atol=1e-6):
            return False

        centered = X - np.mean(X, axis=0, keepdims=True)
        singular_values = np.linalg.svd(centered, compute_uv=False)
        optimum = float(np.sum(singular_values[:k] ** 2))
        energy = float(np.sum((centered @ V.T) ** 2))
        return abs(energy - optimum) <= 1e-6 * max(1.0, abs(optimum))
    except Exception:
        return False
