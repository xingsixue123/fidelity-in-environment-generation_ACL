import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["A"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not np.all(np.isfinite(A)):
            return False
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        X = np.asarray(solution["X"], dtype=float)
        if X.shape != (n, n):
            return False
        if not np.all(np.isfinite(X)):
            return False

        scale = max(1.0, float(np.linalg.norm(A, "fro")))

        # X must be symmetric and positive semidefinite.
        if np.max(np.abs(X - X.T)) > 1e-7 * scale:
            return False
        evX = np.linalg.eigvalsh((X + X.T) / 2.0)
        if evX.size and np.min(evX) < -1e-7 * scale:
            return False

        # Reference projection = sum_i max(lambda_i, 0) u_i u_i^T.
        w, V = np.linalg.eigh(A)
        Xref = (V * np.maximum(w, 0.0)) @ V.T
        err = np.linalg.norm(X - Xref, "fro")
        return bool(err <= 1e-7 * scale)
    except Exception:
        return False
