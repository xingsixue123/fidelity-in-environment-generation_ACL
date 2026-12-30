import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["matrix"], dtype=float)
        if a.ndim != 2 or not np.all(np.isfinite(a)):
            return False
        n, m = a.shape
        if n == 0 or m < n:
            return False
        if not isinstance(solution, dict) or "QR" not in solution:
            return False
        qr = solution["QR"]
        if not isinstance(qr, dict):
            return False
        q = np.asarray(qr["Q"], dtype=float)
        r = np.asarray(qr["R"], dtype=float)
        if q.shape != (n, n) or r.shape != (n, m):
            return False
        if not (np.all(np.isfinite(q)) and np.all(np.isfinite(r))):
            return False
        scale = max(1.0, float(np.linalg.norm(a, "fro")))
        if np.linalg.norm(q.T @ q - np.eye(n), "fro") > 1e-6 * max(1.0, np.sqrt(n)):
            return False
        if np.linalg.norm(np.tril(r, -1), "fro") > 1e-7 * scale:
            return False
        return np.linalg.norm(q @ r - a, "fro") <= 1e-6 * scale
    except Exception:
        return False
