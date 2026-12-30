import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        G = np.asarray(solution["solution"], dtype=float)
        if A.ndim != 2 or B.shape != A.shape or G.shape != A.shape:
            return False
        if not all(np.all(np.isfinite(x)) for x in (A, B, G)):
            return False
        if not np.allclose(G.T @ G, np.eye(A.shape[0]), rtol=1e-6, atol=1e-7):
            return False
        if not np.allclose(G @ G.T, np.eye(A.shape[0]), rtol=1e-6, atol=1e-7):
            return False
        objective = float(np.linalg.norm(G @ A - B, ord="fro") ** 2)
        _, _, Vt = np.linalg.svd(B @ A.T)
        optimal_G = np.linalg.svd(B @ A.T)[0] @ Vt
        optimal_objective = float(np.linalg.norm(optimal_G @ A - B, ord="fro") ** 2)
        return objective <= optimal_objective + 1e-6 * (1.0 + np.linalg.norm(B) ** 2)
    except Exception:
        return False
