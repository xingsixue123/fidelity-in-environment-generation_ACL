import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        decomposition = solution["QR"]
        q = np.asarray(decomposition["Q"], dtype=float)
        r = np.asarray(decomposition["R"], dtype=float)
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or q.ndim != 2 or r.ndim != 2 or q.shape[0] != matrix.shape[0]:
            return False
        if r.shape != (q.shape[1], matrix.shape[1]):
            return False
        if q.shape[1] > matrix.shape[0] or not (np.isfinite(matrix).all() and np.isfinite(q).all() and np.isfinite(r).all()):
            return False
        if np.max(np.abs(q.T @ q - np.eye(q.shape[1]))) > 1e-6:
            return False
        if np.any(np.abs(np.tril(r, -1)) > 1e-7 * (1.0 + np.linalg.norm(r))):
            return False
        return np.allclose(q @ r, matrix, rtol=1e-6, atol=1e-7 * (1.0 + np.linalg.norm(matrix)))
    except Exception:
        return False
