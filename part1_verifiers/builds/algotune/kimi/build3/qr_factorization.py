import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2:
            return False
        rows, columns = matrix.shape
        factors = solution["QR"]
        q_matrix = np.asarray(factors["Q"], dtype=float)
        r_matrix = np.asarray(factors["R"], dtype=float)
        reduced = min(rows, columns)
        valid_shapes = (q_matrix.shape == (rows, reduced) and r_matrix.shape == (reduced, columns))
        complete = (q_matrix.shape == (rows, rows) and r_matrix.shape == (rows, columns))
        if not (valid_shapes or complete):
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix, q_matrix, r_matrix)):
            return False
        tolerance = 2e-7 * max(1.0, float(np.linalg.norm(matrix, ord=np.inf)))
        if not np.allclose(q_matrix.T @ q_matrix, np.eye(q_matrix.shape[1]), rtol=1e-6, atol=1e-7):
            return False
        if np.max(np.abs(np.tril(r_matrix, -1)), initial=0.0) > tolerance:
            return False
        return bool(np.allclose(q_matrix @ r_matrix, matrix, rtol=2e-7, atol=tolerance))
    except Exception:
        return False
