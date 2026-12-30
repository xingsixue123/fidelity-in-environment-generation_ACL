import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        X = np.asarray(solution["X"], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or X.shape != (n, n):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(A))):
            return False
        scale = max(1.0, float(np.linalg.norm(A)))
        if not np.allclose(X, X.T, rtol=1e-7, atol=1e-8 * scale):
            return False
        if np.linalg.eigvalsh((X + X.T) * 0.5).min(initial=0.0) < -2e-7 * scale:
            return False
        values, vectors = np.linalg.eigh(A)
        expected = (vectors * np.maximum(values, 0.0)) @ vectors.T
        return bool(np.allclose(X, expected, rtol=3e-6, atol=3e-7 * scale))
    except Exception:
        return False
