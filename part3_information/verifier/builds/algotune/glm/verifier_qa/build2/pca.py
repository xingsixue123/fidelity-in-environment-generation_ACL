import numpy as np
from _validator_common import is_matrix


def is_solution(problem, solution):
    try:
        if not is_matrix(solution):
            return False
        V = np.asarray(solution, dtype=float)
        X = np.asarray(problem["X"], dtype=float)
        k = problem["n_components"]
        if X.ndim != 2 or V.shape != (k, X.shape[1]):
            return False
        if not np.all(np.isfinite(V)):
            return False
        if np.max(np.abs(V @ V.T - np.eye(k))) > 1e-4:
            return False
        centered = X - X.mean(axis=0)
        _, singular, components = np.linalg.svd(centered, full_matrices=False)
        if k > min(X.shape):
            return False
        reference_projection = components[:k].T @ components[:k]
        return bool(np.max(np.abs(V.T @ V - reference_projection)) <= 1e-4 + 1e-5)
    except Exception:
        return False
