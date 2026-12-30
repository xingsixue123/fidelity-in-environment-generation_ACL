import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        k = int(problem["n_components"])
        if data.ndim != 2 or k < 0:
            return False
        m, n_features = data.shape
        if k > n_features:
            return False

        components = np.asarray(solution, dtype=float)
        if components.shape != (k, n_features) or not np.all(np.isfinite(components)):
            return False
        if k > 0 and not np.allclose(components @ components.T, np.eye(k), rtol=1e-6, atol=1e-6):
            return False

        centered = data - data.mean(axis=0, keepdims=True)
        covariance = centered.T @ centered
        achieved = float(np.sum((centered @ components.T) ** 2)) if k > 0 else 0.0
        eigenvalues = np.linalg.eigvalsh(covariance)
        eigenvalues = np.sort(np.maximum(eigenvalues, 0.0))[::-1]
        optimal = float(np.sum(eigenvalues[:k]))
        scale = max(1.0, abs(optimal))
        if achieved < optimal - 1e-5 * scale:
            return False
        if achieved > optimal + 1e-5 * scale:
            return False
        return True
    except Exception:
        return False
