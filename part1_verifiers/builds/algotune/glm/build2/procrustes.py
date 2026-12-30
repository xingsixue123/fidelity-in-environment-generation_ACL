import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        G = np.asarray(solution["solution"], dtype=float)
        if A.ndim != 2 or A.shape != B.shape or G.shape != A.shape:
            return False
        if not np.all(np.isfinite(G)) or not np.allclose(G.T @ G, np.eye(len(A)), atol=2e-5, rtol=1e-5):
            return False
        candidate = float(np.linalg.norm(G @ A - B, ord="fro") ** 2)
        U, _, Vt = np.linalg.svd(B @ A.T)
        reference = U @ Vt
        reference_objective = float(np.linalg.norm(reference @ A - B, ord="fro") ** 2)
        return candidate <= reference_objective + 1e-6 * (1.0 + abs(reference_objective))
    except Exception:
        return False
