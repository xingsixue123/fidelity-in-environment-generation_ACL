import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem['A'], dtype=float)
        B = np.asarray(problem['B'], dtype=float)
        if A.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        if not (np.all(np.isfinite(A)) and np.all(np.isfinite(B))):
            return False
        G = np.asarray(solution['solution'], dtype=float)
        n = A.shape[0]
        if G.shape != (n, n) or not np.all(np.isfinite(G)):
            return False
        scale = 1.0 + float(np.max(np.abs(G)))
        if not np.allclose(G.T @ G, np.eye(n), atol=1e-5 * scale, rtol=0.0):
            return False
        if not np.allclose(G @ G.T, np.eye(n), atol=1e-5 * scale, rtol=0.0):
            return False
        obj = float(np.sum((G @ A - B) ** 2))
        # Optimal trace equals sum of singular values of B A^T.
        M = B @ A.T
        sv = np.linalg.svd(M, compute_uv=False)
        min_obj = float(np.sum(A * A) + np.sum(B * B) - 2.0 * np.sum(sv))
        return obj <= min_obj + 1e-5 * (1.0 + abs(min_obj)) + 1e-7 * (np.sum(A * A) + np.sum(B * B))
    except Exception:
        return False
