import numpy as np


def is_solution(problem, solution):
    try:
        a = np.asarray(problem["A"], dtype=float)
        b = np.asarray(problem["B"], dtype=float)
        g = np.asarray(solution["solution"], dtype=float)
        if g.shape != a.shape or not np.all(np.isfinite(g)):
            return False
        if not np.allclose(g.T @ g, np.eye(a.shape[0]), atol=1e-7, rtol=1e-7):
            return False
        if not np.allclose(g @ g.T, np.eye(a.shape[0]), atol=1e-7, rtol=1e-7):
            return False
        candidate = np.linalg.norm(g @ a - b, "fro") ** 2
        u, _, vt = np.linalg.svd(b @ a.T, full_matrices=False)
        optimum = u @ vt
        optimal = np.linalg.norm(optimum @ a - b, "fro") ** 2
        return candidate <= optimal + 1e-6 * max(1, abs(optimal))
    except Exception:
        return False

