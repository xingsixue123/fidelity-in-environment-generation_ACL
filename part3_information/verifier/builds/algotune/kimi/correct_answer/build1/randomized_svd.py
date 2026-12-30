import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        U = np.asarray(solution["U"], dtype=float)
        S = np.asarray(solution["S"], dtype=float)
        V = np.asarray(solution["V"], dtype=float)
        k = int(problem["n_components"])
        if A.ndim != 2 or U.shape != (A.shape[0], k) or S.shape != (k,) or V.shape != (A.shape[1], k):
            return False
        if not all(np.all(np.isfinite(M)) for M in (A, U, S, V)):
            return False
        if k == 0:
            return bool(U.shape == (A.shape[0], 0) and V.shape == (A.shape[1], 0))
        if np.any(S < -1e-8) or np.any(np.diff(S) > 1e-7 * max(1.0, float(S[0]))):
            return False
        if not np.allclose(U.T @ U, np.eye(k), rtol=3e-5, atol=3e-6):
            return False
        if not np.allclose(V.T @ V, np.eye(k), rtol=3e-5, atol=3e-6):
            return False
        norm_A = max(1.0, float(np.linalg.norm(A)))
        actual_error = float(np.linalg.norm(A - (U * S) @ V.T))
        n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        Ur, Sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
        reference_error = float(np.linalg.norm(A - (Ur * Sr) @ Vtr))
        return bool(actual_error <= 1.1 * reference_error + 1e-5 * norm_A)
    except Exception:
        return False
