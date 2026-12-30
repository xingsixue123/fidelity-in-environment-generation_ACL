"""Validator for the randomized/truncated SVD task."""
import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if A.ndim != 2 or k < 1:
            return False
        n, m = A.shape
        if k > min(n, m):
            return False

        U = np.asarray(solution["U"], dtype=float)
        S = np.asarray(solution["S"], dtype=float).reshape(-1)
        V = np.asarray(solution["V"], dtype=float)
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(S)) and np.all(np.isfinite(V))):
            return False
        if np.min(S) < -1e-6:
            return False
        if np.any(np.diff(S) > 1e-6 * max(1.0, float(np.max(np.abs(S))))):
            return False

        if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-5 * max(1.0, k):
            return False
        if np.max(np.abs(V.T @ V - np.eye(k))) > 1e-5 * max(1.0, k):
            return False

        scale = max(1.0, float(np.linalg.norm(A)))
        user_err = float(np.linalg.norm(A - (U * S) @ V.T))

        matrix_type = problem.get("matrix_type", "low_rank")
        n_iter = 10 if matrix_type == "ill_conditioned" else 5
        Uref, Sref, Vtref = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
        ref_err = float(np.linalg.norm(A - (Uref * Sref) @ Vtref))
        # The exact truncated SVD can only improve on the reference.  Require the
        # submitted approximation to be at least as good as the reference one.
        return user_err <= ref_err * (1.0 + 1e-3) + 1e-6 * scale + 1e-9
    except Exception:
        return False
