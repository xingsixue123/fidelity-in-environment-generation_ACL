import numpy as np


def is_solution(problem, solution):
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        rank = int(problem["n_components"])
        u = np.asarray(solution["U"], dtype=float)
        s = np.asarray(solution["S"], dtype=float)
        v = np.asarray(solution["V"], dtype=float)
        if u.shape != (matrix.shape[0], rank) or v.shape != (matrix.shape[1], rank) or s.shape != (rank,):
            return False
        if not np.all(np.isfinite(u)) or not np.all(np.isfinite(s)) or not np.all(np.isfinite(v)):
            return False
        if np.any(s < -1e-8):
            return False
        if not np.allclose(u.T @ u, np.eye(rank), atol=1e-5, rtol=1e-5):
            return False
        if not np.allclose(v.T @ v, np.eye(rank), atol=1e-5, rtol=1e-5):
            return False
        _, singular_values, _ = np.linalg.svd(matrix, full_matrices=False)
        if not np.allclose(s, singular_values[:rank], atol=1e-5, rtol=1e-3):
            return False
        approximation = (u * s) @ v.T
        residual = np.linalg.norm(matrix - approximation, "fro")
        optimal = np.linalg.norm(matrix, "fro") if rank >= len(singular_values) else np.linalg.norm(singular_values[rank:])
        return residual <= optimal + 1e-5 * max(1.0, np.linalg.norm(matrix, "fro"))
    except Exception:
        return False

