import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2:
            return False
        factors = solution["QR"]
        q = np.asarray(factors["Q"], dtype=float)
        r = np.asarray(factors["R"], dtype=float)
        rows, columns = matrix.shape
        rank_bound = min(rows, columns)
        if q.shape != (rows, rank_bound) or r.shape != (rank_bound, columns):
            return False
        if not np.all(np.isfinite(q)) or not np.all(np.isfinite(r)):
            return False
        if not np.allclose(q.T @ q, np.eye(rank_bound), rtol=1e-7, atol=1e-8):
            return False
        if not np.allclose(np.tril(r, -1), 0, rtol=0, atol=1e-9):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix)))
        return bool(np.allclose(q @ r, matrix, rtol=1e-7, atol=1e-8 * scale))
    except BaseException:
        return False
