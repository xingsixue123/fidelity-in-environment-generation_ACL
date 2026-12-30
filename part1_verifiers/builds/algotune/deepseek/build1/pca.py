import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        r = int(problem["n_components"])
        if X.ndim != 2 or not np.all(np.isfinite(X)) or r <= 0 or r > min(X.shape):
            return False
        V = np.asarray(solution, dtype=float)
        if V.shape != (r, X.shape[1]) or not np.all(np.isfinite(V)):
            return False
        if not np.allclose(V @ V.T, np.eye(r), rtol=0.0, atol=1e-6):
            return False
        Xc = X - X.mean(axis=0, keepdims=True)
        captured = float(np.linalg.norm(Xc @ V.T, ord="fro") ** 2)
        sv = np.linalg.svd(Xc, compute_uv=False)
        optimum = float(np.sum(sv[:r] ** 2))
        return captured >= optimum - 1e-5 * max(1.0, abs(optimum))
    except Exception:
        return False
