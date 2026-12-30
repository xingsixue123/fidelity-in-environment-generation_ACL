import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or B.shape != A.shape:
            return False
        if not np.all(np.isfinite(A)) or not np.all(np.isfinite(B)):
            return False
        G = np.asarray(solution.get("solution"), dtype=float)
        n = A.shape[0]
        if G.shape != (n, n) or not np.all(np.isfinite(G)):
            return False
        if not np.allclose(G.T @ G, np.eye(n), rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(G @ G.T, np.eye(n), rtol=1e-6, atol=1e-6):
            return False

        M = B @ A.T
        singular_values = np.linalg.svd(M, compute_uv=False)
        normA = float(np.sum(A * A))
        normB = float(np.sum(B * B))
        optimum = normA + normB - 2.0 * float(np.sum(singular_values))
        objective = float(np.sum((G @ A - B) ** 2))
        tolerance = 1e-6 * max(1.0, abs(optimum), normA + normB)
        return abs(objective - optimum) <= tolerance
    except Exception:
        return False
