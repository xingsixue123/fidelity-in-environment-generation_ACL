import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if matrix.ndim != 2 or k < 0:
            return False
        n, m = matrix.shape
        if k > min(n, m):
            return False

        u = np.asarray(solution["U"], dtype=float)
        s = np.asarray(solution["S"], dtype=float).reshape(-1)
        v = np.asarray(solution["V"], dtype=float)
        if u.shape != (n, k) or s.size != k or v.shape != (m, k):
            return False
        if not (np.all(np.isfinite(u)) and np.all(np.isfinite(s)) and np.all(np.isfinite(v))):
            return False
        if np.any(s < -1e-8):
            return False
        max_s = float(np.max(np.abs(s))) if s.size else 0.0
        if np.any(np.diff(s) > 1e-8 * max(1.0, max_s)):
            return False

        if k > 0:
            if not np.allclose(u.T @ u, np.eye(k), rtol=1e-5, atol=1e-5):
                return False
            if not np.allclose(v.T @ v, np.eye(k), rtol=1e-5, atol=1e-5):
                return False

        reconstruction = u @ np.diag(s) @ v.T
        achieved = float(np.linalg.norm(matrix - reconstruction))
        singular_values = np.linalg.svd(matrix, compute_uv=False)
        best = float(np.sqrt(np.sum(singular_values[k:] ** 2)))
        scale = max(1.0, float(np.linalg.norm(matrix)))
        if achieved > best * 1.01 + 1e-6 * scale:
            return False
        return True
    except Exception:
        return False
