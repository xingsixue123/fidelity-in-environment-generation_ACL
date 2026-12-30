import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        components = np.asarray(solution, dtype=float)
        count = int(problem["n_components"])
        if data.ndim != 2 or components.shape != (count, data.shape[1]):
            return False
        if count < 1 or count > min(data.shape) or not np.all(np.isfinite(data)) or not np.all(np.isfinite(components)):
            return False
        if not np.allclose(components @ components.T, np.eye(count), rtol=2e-6, atol=2e-7):
            return False
        centered = data - data.mean(axis=0)
        covariance = centered.T @ centered
        dimension = covariance.shape[0]
        top = scipy.linalg.eigh(covariance, subset_by_index=(dimension - count, dimension - 1), eigvals_only=True)
        optimum = float(np.sum(top))
        objective = float(np.sum((centered @ components.T) ** 2))
        return bool(objective >= optimum - 2e-6 * max(1.0, abs(optimum)))
    except Exception:
        return False
