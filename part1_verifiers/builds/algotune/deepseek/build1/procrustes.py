import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or B.shape != A.shape:
            return False
        if not np.all(np.isfinite(A)) or not np.all(np.isfinite(B)):
            return False
        if not isinstance(solution, dict):
            return False
        G = np.asarray(solution["solution"], dtype=float)
        n = A.shape[0]
        if G.shape != (n, n) or not np.all(np.isfinite(G)):
            return False
        if not np.allclose(G.T @ G, np.eye(n), rtol=0.0, atol=1e-6):
            return False
        if not np.allclose(G @ G.T, np.eye(n), rtol=0.0, atol=1e-6):
            return False
        objective = float(np.linalg.norm(G @ A - B, ord="fro") ** 2)
        singular = np.linalg.svd(B @ A.T, compute_uv=False)
        optimum = float(np.linalg.norm(A, ord="fro") ** 2 + np.linalg.norm(B, ord="fro") ** 2 - 2 * np.sum(singular))
        optimum = max(0.0, optimum)
        return objective <= optimum + 1e-5 * max(1.0, abs(optimum), float(np.linalg.norm(A) ** 2 + np.linalg.norm(B) ** 2))
    except Exception:
        return False
