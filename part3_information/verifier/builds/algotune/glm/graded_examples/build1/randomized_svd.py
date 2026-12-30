import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        U = np.asarray(solution["U"], dtype=float)
        S = np.asarray(solution["S"], dtype=float).ravel()
        V = np.asarray(solution["V"], dtype=float)
        m, n = A.shape
        if A.ndim != 2 or U.shape != (m, k) or V.shape != (n, k) or S.shape != (k,):
            return False
        if not np.all(np.isfinite(A)) or not np.all(np.isfinite(U)) or not np.all(np.isfinite(V)) or not np.all(np.isfinite(S)):
            return False
        if np.any(S < 0) or np.any(S[:-1] < S[1:] - 1e-8 * max(1, S[0])):
            return False
        if not np.allclose(U.T @ U, np.eye(k), atol=1e-6, rtol=1e-6) or not np.allclose(V.T @ V, np.eye(k), atol=1e-6, rtol=1e-6):
            return False
        residual = float(np.linalg.norm(A - U @ np.diag(S) @ V.T, ord="fro"))
        singular_values = np.linalg.svd(A, compute_uv=False)
        exact_residual = float(np.sqrt(np.sum(singular_values[k:]**2)))
        if k < len(singular_values):
            if np.any(S < singular_values[k - 1] - 1e-5 * max(1, singular_values[k - 1])):
                return False
        return bool(residual <= exact_residual * 1.02 + 1e-8)
    except Exception:
        return False
