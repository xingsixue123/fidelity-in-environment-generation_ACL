import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        if not isinstance(solution, dict):
            return False
        X = np.asarray(solution["X"], dtype=float)
        n = A.shape[0]
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False
        sym = (A + A.T) / 2.0
        vals, vecs = np.linalg.eigh(sym)
        ref = (vecs * np.maximum(vals, 0.0)[None, :]) @ vecs.T
        scale = max(1.0, float(np.linalg.norm(A, ord="fro")), float(np.linalg.norm(X, ord="fro")))
        return np.linalg.norm(X - ref, ord="fro") <= 1e-5 * scale
    except Exception:
        return False
