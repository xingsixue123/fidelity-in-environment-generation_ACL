import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or type(solution.get("sqrtm")) is not dict or "X" not in solution["sqrtm"]:
            return False
        raw = solution["sqrtm"]["X"]
        if type(raw) is not list or any(type(row) is not list for row in raw):
            return False
        matrix = np.asarray(problem["matrix"], dtype=complex)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        if len(raw) == 0:
            try:
                scipy.linalg.sqrtm(matrix, disp=False)
                return False
            except Exception:
                return True
        X = np.asarray(raw, dtype=complex)
        if X.shape != matrix.shape or not np.all(np.isfinite(X)):
            return False
        return bool(np.allclose(X @ X, matrix, rtol=1e-5, atol=1e-8))
    except Exception:
        return False
