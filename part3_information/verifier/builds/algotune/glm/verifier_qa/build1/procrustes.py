import numpy as np


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        G = np.asarray(solution["solution"], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or B.shape != (n, n) or G.shape != (n, n):
            return False
        if not np.isfinite(A).all() or not np.isfinite(B).all() or not np.isfinite(G).all():
            return False
        if not np.allclose(G.T @ G, np.eye(n), rtol=1e-5, atol=1e-5):
            return False
        reference = np.linalg.svd(B @ A.T)[0] @ np.linalg.svd(B @ A.T)[2]
        return bool(np.allclose(G, reference, rtol=1e-5, atol=1e-5))
    except Exception:
        return False
