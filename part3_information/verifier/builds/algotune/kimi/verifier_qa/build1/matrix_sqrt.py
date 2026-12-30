import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or type(solution.get("sqrtm")) is not dict:
            return False
        raw = solution["sqrtm"].get("X")
        if type(raw) is not list or any(type(row) is not list for row in raw):
            return False
        matrix = np.asarray(problem["matrix"], dtype=complex)
        n = matrix.shape[0]
        if matrix.shape != (n, n):
            return False
        if len(raw) == 0:
            try:
                reference, error = scipy.linalg.sqrtm(matrix, disp=False)
                return bool(not np.all(np.isfinite(reference)) or not np.isfinite(error))
            except Exception:
                return True
        root = np.asarray(raw, dtype=complex)
        if root.shape != (n, n) or not np.all(np.isfinite(root)):
            return False
        return bool(np.allclose(root @ root, matrix, rtol=1e-5, atol=1e-8))
    except Exception:
        return False
