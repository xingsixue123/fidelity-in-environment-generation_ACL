import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2:
            return False
        factors = solution["QR"]
        orthogonal = np.asarray(factors["Q"], dtype=float)
        upper = np.asarray(factors["R"], dtype=float)
        rows, columns = matrix.shape
        rank = min(rows, columns)
        if orthogonal.shape != (rows, rank) or upper.shape != (rank, columns):
            return False
        if not all(np.all(np.isfinite(value)) for value in (matrix, orthogonal, upper)):
            return False
        if not np.allclose(orthogonal.T @ orthogonal, np.eye(rank), rtol=2e-6, atol=2e-7):
            return False
        if not np.allclose(upper, np.triu(upper), rtol=0.0, atol=1e-8 * max(1.0, float(np.max(np.abs(matrix), initial=0.0)))):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        return bool(np.allclose(orthogonal @ upper, matrix, rtol=2e-7, atol=2e-7 * scale))
    except BaseException:
        return False
