import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        V = np.asarray(solution, dtype=float)
        k = int(problem["n_components"])
        if X.ndim != 2 or V.shape != (k, X.shape[1]) or k < 1:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(V))):
            return False
        if not np.allclose(V @ V.T, np.eye(k), rtol=2e-6, atol=2e-7):
            return False
        centered = X - X.mean(axis=0)
        covariance = centered.T @ centered
        eigenvalues = np.linalg.eigvalsh(covariance)
        optimal = float(np.sum(eigenvalues[-k:]))
        actual = float(np.linalg.norm(centered @ V.T) ** 2)
        tolerance = 3e-6 * max(1.0, optimal)
        return bool(abs(actual - optimal) <= tolerance)
    except Exception:
        return False
