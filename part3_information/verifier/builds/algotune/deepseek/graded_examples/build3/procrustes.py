import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        B = np.asarray(problem["B"], dtype=float)
        if A.ndim != 2 or B.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        G = np.asarray(solution["solution"], dtype=float)
        if G.shape != (n, n):
            return False
        if not np.all(np.isfinite(G)):
            return False

        # Orthogonality.
        if np.max(np.abs(G.T @ G - np.eye(n))) > 1e-6:
            return False
        if np.max(np.abs(G @ G.T - np.eye(n))) > 1e-6:
            return False

        # Compare against the optimal objective value of the Procrustes problem.
        M = B @ A.T
        try:
            U, _, Vt = np.linalg.svd(M)
            Gopt = U @ Vt
        except np.linalg.LinAlgError:
            return False
        obj = float(np.linalg.norm(G @ A - B, "fro") ** 2)
        opt = float(np.linalg.norm(Gopt @ A - B, "fro") ** 2)
        return bool(obj <= opt + 1e-6 * max(1.0, abs(opt)))
    except Exception:
        return False
