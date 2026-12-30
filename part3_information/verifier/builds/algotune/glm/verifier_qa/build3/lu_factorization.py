import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("LU"), dict):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        factors = solution["LU"]
        if not all(k in factors for k in ("P", "L", "U")):
            return False
        p = np.asarray(factors["P"], dtype=float)
        lower = np.asarray(factors["L"], dtype=float)
        upper = np.asarray(factors["U"], dtype=float)
        n = matrix.shape[0]
        if p.shape != (n, n) or lower.shape != (n, n) or upper.shape != (n, n):
            return False
        if not np.all(np.isfinite(p)) or not np.all(np.isfinite(lower)) or not np.all(np.isfinite(upper)):
            return False
        if np.any(np.abs(p - ((p > 0.5) & (p >= 0.5))) > 1e-8):
            return False
        p = (p > 0.5).astype(float)
        if not np.allclose(p @ p.T, np.eye(n), atol=1e-8) or np.any(np.sum(p, axis=0) != 1.0) or np.any(np.sum(p, axis=1) != 1.0):
            return False
        lower_indices = np.tril_indices(n, -1)
        upper_indices = np.triu_indices(n, 1)
        if np.any(np.abs(upper[lower_indices]) > 1e-8) or np.any(np.abs(lower[upper_indices]) > 1e-8):
            return False
        return bool(np.all(np.abs(p @ lower @ upper - matrix) <= 1e-6 + 1e-6 * np.abs(matrix)))
    except Exception:
        return False
