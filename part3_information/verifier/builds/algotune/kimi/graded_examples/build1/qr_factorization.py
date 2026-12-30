import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        factors = solution["QR"]
        q = np.asarray(factors["Q"], dtype=float)
        r = np.asarray(factors["R"], dtype=float)
        if matrix.ndim != 2 or q.ndim != 2 or r.ndim != 2:
            return False
        m, n = matrix.shape
        if q.shape[0] != m or r.shape[1] != n or q.shape[1] != r.shape[0]:
            return False
        if q.shape[1] not in (min(m, n), m):
            return False
        if not np.all(np.isfinite(q)) or not np.all(np.isfinite(r)):
            return False
        if not np.allclose(q.T @ q, np.eye(q.shape[1]), rtol=1e-6, atol=1e-7):
            return False
        if np.max(np.abs(np.tril(r, -1)), initial=0.0) > 1e-8 * max(1.0, float(np.max(np.abs(matrix), initial=0.0))):
            return False
        return bool(np.allclose(q @ r, matrix, rtol=1e-6, atol=1e-8))
    except Exception:
        return False
