import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        X = np.asarray(solution["X"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or X.shape != A.shape:
            return False
        if not np.all(np.isfinite(X)) or not np.allclose(X, X.T, atol=1e-6):
            return False
        symmetric = (A + A.T) / 2
        values, vectors = np.linalg.eigh(symmetric)
        reference = (vectors * np.maximum(values, 0)) @ vectors.T
        scale = max(1.0, float(np.linalg.norm(symmetric, ord=2)))
        return bool(np.linalg.norm(X - reference, ord=2) <= 1e-6 * scale)
    except Exception:
        return False
