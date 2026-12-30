import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        B = np.asarray(problem['B'], dtype=float)
        if A.ndim != 2 or B.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'solution' not in solution:
            return False
        G = np.asarray(solution['solution'], dtype=float)
        if G.shape != (n, n) or not np.all(np.isfinite(G)):
            return False

        if not np.allclose(G.T @ G, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        if not np.allclose(G @ G.T, np.eye(n), rtol=1e-6, atol=1e-7):
            return False

        # Compare the attained objective with the optimal orthogonal Procrustes value.
        U, _, Vt = np.linalg.svd(B @ A.T)
        Gref = U @ Vt
        cost = float(np.linalg.norm(G @ A - B) ** 2)
        ref = float(np.linalg.norm(Gref @ A - B) ** 2)
        return cost <= ref + 1e-6 * (1.0 + abs(ref))
    except Exception:
        return False
