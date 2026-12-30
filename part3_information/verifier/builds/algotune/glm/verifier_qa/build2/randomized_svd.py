import numpy as np
from _validator_common import is_matrix, is_vector


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        A = np.asarray(problem["matrix"], dtype=float)
        k = problem["n_components"]
        if A.ndim != 2 or not isinstance(k, int) or not 1 <= k <= min(A.shape):
            return False
        U, S, V = solution.get("U"), solution.get("S"), solution.get("V")
        if not is_matrix(U, A.shape[0], k) or not is_matrix(V, A.shape[1], k) or not is_vector(S, k):
            return False
        U, S, V = np.asarray(U, dtype=float), np.asarray(S, dtype=float), np.asarray(V, dtype=float)
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(V)) and np.all(np.isfinite(S))):
            return False
        if np.any(S < 0) or np.any(np.diff(S) > 0):
            return False
        if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-5 or np.max(np.abs(V.T @ V - np.eye(k))) > 1e-5:
            return False
        relative = np.linalg.norm(A - (U * S) @ V.T, "fro") / max(1.0, np.linalg.norm(A, "fro"))
        kind = problem.get("matrix_type", "low_rank")
        base = 2.0 if kind == "ill_conditioned" else 1.5 if kind == "sparse" else 0.8
        tolerance = base * (1 + max(A.shape) / 2000) * (1 + 2 * (1 - k / min(A.shape)))
        return relative <= min(0.9, tolerance)
    except Exception:
        return False
