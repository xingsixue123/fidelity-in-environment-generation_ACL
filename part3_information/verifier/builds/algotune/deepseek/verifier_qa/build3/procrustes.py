import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['A'], dtype=float)
        B = np.asarray(problem['B'], dtype=float)
        if A.ndim != 2 or B.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not (np.all(np.isfinite(A)) and np.all(np.isfinite(B))):
            return False

        if not isinstance(solution, dict) or 'solution' not in solution:
            return False
        G = np.asarray(solution['solution'], dtype=float)
        if G.shape != (n, n) or not np.all(np.isfinite(G)):
            return False

        # Orthogonality.
        if np.max(np.abs(G.T @ G - np.eye(n))) > 1e-5:
            return False
        if np.max(np.abs(G @ G.T - np.eye(n))) > 1e-5:
            return False

        M = B @ A.T
        try:
            U, _, Vt = np.linalg.svd(M)
        except Exception:
            return False
        G_ref = U @ Vt
        if not np.allclose(G, G_ref, rtol=1e-5, atol=1e-5):
            return False
        return True
    except Exception:
        return False
