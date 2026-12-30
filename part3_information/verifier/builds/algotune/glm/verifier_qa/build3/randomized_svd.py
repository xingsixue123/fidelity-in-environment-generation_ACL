import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not all(k in solution for k in ("U", "S", "V")):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if matrix.ndim != 2 or k <= 0 or k > min(matrix.shape):
            return False
        u = np.asarray(solution["U"], dtype=float)
        singular_values = np.asarray(solution["S"], dtype=float)
        v = np.asarray(solution["V"], dtype=float)
        if u.shape != (matrix.shape[0], k) or v.shape != (matrix.shape[1], k) or singular_values.shape != (k,):
            return False
        if not np.all(np.isfinite(u)) or not np.all(np.isfinite(v)) or not np.all(np.isfinite(singular_values)):
            return False
        if np.any(singular_values < 0) or np.any(np.diff(singular_values) > 0):
            return False
        if np.max(np.abs(u.T @ u - np.eye(k))) > 1e-5 or np.max(np.abs(v.T @ v - np.eye(k))) > 1e-5:
            return False
        reconstruction = u @ np.diag(singular_values) @ v.T
        relative_error = float(np.linalg.norm(matrix - reconstruction, "fro") / max(1.0, np.linalg.norm(matrix, "fro")))
        matrix_type = problem.get("matrix_type", "random")
        base = 2.0 if matrix_type == "ill_conditioned" else 1.5 if matrix_type == "sparse" else 0.8 if matrix_type == "low_rank" else 1.0
        tolerance = base * (1 + max(matrix.shape) / 2000.0) * (1 + 2 * (1 - k / min(matrix.shape)))
        return relative_error <= min(0.9, tolerance)
    except Exception:
        return False
