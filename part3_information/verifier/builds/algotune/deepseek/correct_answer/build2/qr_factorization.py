import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2:
            return False
        n, m = matrix.shape
        k = min(n, m)

        qr = solution["QR"]
        q = np.asarray(qr["Q"], dtype=float)
        r = np.asarray(qr["R"], dtype=float)
        if q.shape != (n, k) or r.shape != (k, m):
            return False
        if not (np.all(np.isfinite(q)) and np.all(np.isfinite(r))):
            return False

        scale = max(1.0, float(np.linalg.norm(matrix)))
        atol = 1e-7 * scale
        if not np.allclose(q.T @ q, np.eye(k), rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(np.tril(r, -1), 0.0, rtol=0.0, atol=atol):
            return False
        if not np.allclose(q @ r, matrix, rtol=1e-6, atol=atol):
            return False
        return True
    except Exception:
        return False
