import numpy as np


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        A = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        U = np.asarray(solution.get("U"), dtype=float)
        S = np.asarray(solution.get("S"), dtype=float)
        V = np.asarray(solution.get("V"), dtype=float)
        n, m = A.shape
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        if not np.isfinite(A).all() or not np.isfinite(U).all() or not np.isfinite(S).all() or not np.isfinite(V).all():
            return False
        if np.any(S < 0.0) or np.any(np.diff(S) > 0.0):
            return False
        if not np.allclose(U.T @ U, np.eye(k), rtol=1e-5, atol=1e-5):
            return False
        if not np.allclose(V.T @ V, np.eye(k), rtol=1e-5, atol=1e-5):
            return False
        residual = np.linalg.norm(A - U @ np.diag(S) @ V.T, "fro") / max(1.0, np.linalg.norm(A, "fro"))
        base = 0.5
        matrix_type = problem.get("matrix_type")
        if matrix_type == "ill_conditioned":
            base *= 2.0
        elif matrix_type == "sparse":
            base *= 1.5
        elif matrix_type == "low_rank":
            base *= 0.8
        tol = base * (1.0 + max(n, m) / 2000.0) * (1.0 + 2.0 * (1.0 - k / min(n, m)))
        return bool(residual <= min(0.9, tol))
    except Exception:
        return False
