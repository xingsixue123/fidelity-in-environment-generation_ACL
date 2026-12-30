import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A, B = np.asarray(problem['A'], dtype=float), np.asarray(problem['B'], dtype=float)
        G = np.asarray(solution['solution'], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or B.shape != A.shape or G.shape != A.shape or not np.isfinite(G).all():
            return False
        U, _, Vt = np.linalg.svd(B @ A.T)
        ref = U @ Vt
        return np.allclose(G.T @ G, np.eye(n), rtol=0, atol=1e-5) and np.allclose(G, ref, rtol=1e-5, atol=1e-5)
    except Exception:
        return False
