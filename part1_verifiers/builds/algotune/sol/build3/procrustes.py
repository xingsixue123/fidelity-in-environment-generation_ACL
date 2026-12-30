import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        B = np.asarray(problem['B'], dtype=float)
        if np.asarray(solution['solution']).dtype.kind not in 'biuf':
            return False
        G = np.asarray(solution['solution'], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or B.shape != A.shape or G.shape != A.shape or not np.isfinite(G).all():
            return False
        u, s, vt = np.linalg.svd(B @ A.T)
        optimum = np.linalg.norm(A)**2 + np.linalg.norm(B)**2 - 2 * s.sum()
        cost = np.linalg.norm(G @ A - B)**2
        return (np.allclose(G.T @ G, np.eye(n), atol=1e-6)
                and cost <= max(0, optimum) + 1e-6 * max(1, np.linalg.norm(A)**2 + np.linalg.norm(B)**2))
    except Exception:
        return False
