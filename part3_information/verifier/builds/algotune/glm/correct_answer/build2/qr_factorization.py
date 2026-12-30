import numpy as np


def is_solution(problem, solution):
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] < 1 or matrix.shape[0] > matrix.shape[1]:
            return False
        qr = solution["QR"]
        q = np.asarray(qr["Q"], dtype=float)
        r = np.asarray(qr["R"], dtype=float)
        if q.shape != (matrix.shape[0], matrix.shape[0]) or r.shape != matrix.shape:
            return False
        if not np.allclose(q.T @ q, np.eye(matrix.shape[0]), atol=1e-7, rtol=1e-7):
            return False
        if not np.allclose(np.tril(r, -1), 0, atol=1e-7):
            return False
        if not np.allclose(q @ r, matrix, atol=1e-7, rtol=1e-7):
            return False
        return True
    except Exception:
        return False

