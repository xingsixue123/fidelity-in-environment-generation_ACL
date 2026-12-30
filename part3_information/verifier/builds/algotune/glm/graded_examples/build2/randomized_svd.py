import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not {"U", "S", "V"}.issubset(solution):
            return False
        A = np.asarray(problem["matrix"], dtype=float)
        rank = int(problem["n_components"])
        U = np.asarray(solution["U"], dtype=float)
        S = np.asarray(solution["S"], dtype=float).reshape(-1)
        V = np.asarray(solution["V"], dtype=float)
        if A.ndim != 2 or rank <= 0 or rank > min(A.shape):
            return False
        if U.shape != (A.shape[0], rank) or V.shape != (A.shape[1], rank) or S.shape != (rank,):
            return False
        if not all(np.all(np.isfinite(x)) for x in (A, U, S, V)) or np.any(S < 0):
            return False
        if np.any(S[:-1] < S[1:] - 1e-8 * (1.0 + S[:-1])):
            return False
        if not np.allclose(U.T @ U, np.eye(rank), rtol=1e-5, atol=1e-6):
            return False
        if not np.allclose(V.T @ V, np.eye(rank), rtol=1e-5, atol=1e-6):
            return False
        error = float(np.linalg.norm(A - U @ np.diag(S) @ V.T, ord="fro"))
        _, singular_values, _ = np.linalg.svd(A, full_matrices=False)
        optimal_error = float(np.linalg.norm(singular_values[rank:]))
        scale = 1.0 + optimal_error
        return error <= optimal_error * (1.0 + 0.04) + 1e-8 * scale
    except Exception:
        return False
