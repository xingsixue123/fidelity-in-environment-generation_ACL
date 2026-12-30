import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem['X'], dtype=float)
        k = int(problem['n_components'])
        if X.ndim != 2 or not np.all(np.isfinite(X)):
            return False
        m, n = X.shape
        if k < 0 or k > n:
            return False
        V = np.asarray(solution, dtype=float)
        if V.shape != (k, n) or not np.all(np.isfinite(V)):
            return False
        if k == 0:
            return True
        # Rows orthonormal.
        G = V @ V.T
        if not np.allclose(G, np.eye(k), atol=1e-5 * (1.0 + float(np.max(np.abs(V)))), rtol=0.0):
            return False
        Xc = X - X.mean(axis=0, keepdims=True)
        project = Xc @ V.T
        captured = float(np.sum(project * project))
        sv = np.linalg.svd(Xc, compute_uv=False)
        best = float(np.sum(sv[:k] ** 2))
        return captured >= best - 1e-5 * (1.0 + abs(best))
    except Exception:
        return False
