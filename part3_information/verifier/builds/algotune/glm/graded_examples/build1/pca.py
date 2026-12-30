import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        n_components = int(problem["n_components"])
        V = np.asarray(solution, dtype=float)
        m, n = X.shape
        if X.ndim != 2 or V.shape != (n_components, n):
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(V)):
            return False
        if not np.allclose(V @ V.T, np.eye(n_components), atol=1e-7, rtol=1e-7):
            return False
        centered = X - X.mean(axis=0)
        projected = centered @ V.T
        objective = float(np.sum(projected**2))
        singular_values = np.linalg.svd(centered, compute_uv=False)
        optimum = float(np.sum(singular_values[:n_components]**2))
        return objective >= optimum - 1e-6 * max(1, optimum)
    except Exception:
        return False
