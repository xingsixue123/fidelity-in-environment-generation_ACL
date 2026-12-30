import numpy as np


def is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        k = int(problem["n_components"])
        V = np.asarray(solution, dtype=float)
        n_features = X.shape[1]
        if X.ndim != 2 or k < 1 or k > min(X.shape) or V.shape != (k, n_features):
            return False
        if not np.isfinite(X).all() or not np.isfinite(V).all():
            return False
        if not np.allclose(V @ V.T, np.eye(k), rtol=1e-4, atol=1e-5):
            return False
        centered = X - X.mean(axis=0)
        singular_values = np.linalg.svd(centered, compute_uv=False)[:k]
        explained = np.sum((centered @ V.T) ** 2, axis=0)
        if np.any(np.diff(explained) > 1e-5 * max(1.0, explained.max() if len(explained) else 1.0)):
            return False
        return bool(np.allclose(explained, singular_values ** 2, rtol=1e-4, atol=1e-5))
    except Exception:
        return False
