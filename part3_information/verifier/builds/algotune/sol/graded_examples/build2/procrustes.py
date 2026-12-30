import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        B = np.asarray(problem['B'], dtype=float)
        n = A.shape[0]
        G = np.asarray(solution['solution'], dtype=float)
        if G.shape != (n, n) or not np.isfinite(G).all():
            return False
        U, _, Vt = np.linalg.svd(B @ A.T)
        opt = U @ Vt
        loss = np.linalg.norm(G @ A - B, 'fro') ** 2
        best = np.linalg.norm(opt @ A - B, 'fro') ** 2
        return bool(np.linalg.norm(G.T @ G - np.eye(n), ord='fro') <= 1e-6 * n
                    and loss <= best + 1e-6 * max(1.0, np.linalg.norm(A, 'fro') ** 2, np.linalg.norm(B, 'fro') ** 2))
    except Exception:
        return False
