import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        G = np.asarray(solution["solution"], dtype=float)
        if A.ndim != 2 or B.shape != A.shape or G.shape != (A.shape[0], A.shape[0]):
            return False
        if not np.all(np.isfinite(A)) or not np.all(np.isfinite(B)) or not np.all(np.isfinite(G)):
            return False
        if not np.allclose(G.T @ G, np.eye(G.shape[0]), atol=1e-7, rtol=1e-7):
            return False
        optimum = float(np.sum(np.linalg.svd(B @ A.T, compute_uv=False)))
        objective = float(np.sum((G @ A - B)**2))
        return objective <= optimum + 1e-6 * max(1, optimum)
    except Exception:
        return False
