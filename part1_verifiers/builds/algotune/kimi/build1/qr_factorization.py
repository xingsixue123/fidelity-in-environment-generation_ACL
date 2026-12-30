import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        factors = solution["QR"]
        q_matrix = np.asarray(factors["Q"], dtype=float)
        r_matrix = np.asarray(factors["R"], dtype=float)
        if matrix.ndim != 2:
            return False
        rows, columns = matrix.shape
        rank = min(rows, columns)
        if q_matrix.shape != (rows, rank) or r_matrix.shape != (rank, columns):
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix, q_matrix, r_matrix)):
            return False
        scale = max(1.0, float(np.max(np.abs(matrix))) if matrix.size else 1.0)
        if not np.allclose(q_matrix.T @ q_matrix, np.eye(rank), rtol=1e-8, atol=1e-9):
            return False
        if not np.allclose(r_matrix, np.triu(r_matrix), rtol=0, atol=1e-9 * scale):
            return False
        return bool(np.allclose(matrix, q_matrix @ r_matrix, rtol=1e-8, atol=1e-9 * scale))
    except Exception:
        return False
