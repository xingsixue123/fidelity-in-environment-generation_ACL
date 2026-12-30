import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem["X"], dtype=float)
        k = int(problem["n_components"])
        if x.ndim != 2 or k <= 0:
            return False
        if not np.all(np.isfinite(x)):
            return False
        v = np.asarray(solution, dtype=float)
        m, d = x.shape
        if v.shape != (k, d) or not np.all(np.isfinite(v)):
            return False
        if not np.allclose(v @ v.T, np.eye(k), rtol=0.0, atol=1e-6):
            return False
        centered = x - x.mean(axis=0)
        value = float(np.sum((centered @ v.T) ** 2))
        singular = np.linalg.svd(centered, compute_uv=False)
        top = singular[:min(k, singular.size)]
        optimum = float(np.sum(top ** 2))
        return value >= optimum * (1.0 - 1e-6) - 1e-7 * max(1.0, optimum)
    except Exception:
        return False
