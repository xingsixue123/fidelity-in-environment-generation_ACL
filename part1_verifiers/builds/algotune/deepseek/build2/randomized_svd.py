import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if A.ndim != 2 or k < 1 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        U = np.asarray(solution.get("U"), dtype=float)
        S = np.asarray(solution.get("S"), dtype=float)
        V = np.asarray(solution.get("V"), dtype=float)
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        if not np.all(np.isfinite(U)) or not np.all(np.isfinite(S)) or not np.all(np.isfinite(V)):
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord="fro")))
        tol = 1e-7 * scale
        if np.any(S < -tol):
            return False
        if k > 1 and np.any(S[:-1] < S[1:] - 1e-8 * scale):
            return False
        if not np.allclose(U.T @ U, np.eye(k), rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(V.T @ V, np.eye(k), rtol=1e-6, atol=1e-6):
            return False

        reconstruction = (U * S[None, :]) @ V.T
        error = float(np.linalg.norm(A - reconstruction, ord="fro"))
        n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        Ur, Sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
        reference_error = float(np.linalg.norm(A - (Ur * Sr[None, :]) @ Vtr, ord="fro"))
        if error > 1.10 * reference_error + 1e-8 * scale:
            return False

        return bool(np.allclose(S, Sr, rtol=2e-2, atol=1e-8 * scale))
    except Exception:
        return False
