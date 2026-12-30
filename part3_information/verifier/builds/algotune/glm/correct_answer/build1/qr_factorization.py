import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        nested = solution.get("QR")
        if not isinstance(nested, dict) or matrix.ndim != 2 or not np.all(np.isfinite(matrix)):
            return False
        q_matrix = np.asarray(nested["Q"], dtype=float)
        r_matrix = np.asarray(nested["R"], dtype=float)
        rows, columns = matrix.shape
        inner = min(rows, columns)
        if q_matrix.shape != (rows, inner) or r_matrix.shape != (inner, columns):
            return False
        if not np.all(np.isfinite(q_matrix)) or not np.all(np.isfinite(r_matrix)):
            return False
        if not np.allclose(q_matrix.T @ q_matrix, np.eye(inner), rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(r_matrix, np.triu(r_matrix), atol=1e-7):
            return False
        reconstruction_error = float(np.linalg.norm(q_matrix @ r_matrix - matrix))
        return reconstruction_error <= 1e-6 * max(1.0, float(np.linalg.norm(matrix)))
    except Exception:
        return False
