import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("QR"), dict):
            return False
        factors = solution["QR"]
        if not all(k in factors for k in ("Q", "R")):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or not np.all(np.isfinite(matrix)):
            return False
        q = np.asarray(factors["Q"], dtype=float)
        r = np.asarray(factors["R"], dtype=float)
        m, n = matrix.shape
        if q.shape != (m, min(m, n)) or r.shape != (min(m, n), n):
            return False
        if not np.all(np.isfinite(q)) or not np.all(np.isfinite(r)):
            return False
        if np.max(np.abs(q.T @ q - np.eye(q.shape[1]))) > 1e-6:
            return False
        lower_indices = np.tril_indices(r.shape[0], -1)
        if np.any(np.abs(r[lower_indices]) > 1e-6):
            return False
        return bool(np.all(np.abs(q @ r - matrix) <= 1e-6 + 1e-6 * np.abs(matrix)))
    except Exception:
        return False
