import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["A"], dtype=float)
        b = np.asarray(problem["B"], dtype=float)
        g = np.asarray(solution["solution"], dtype=float)
        if a.ndim != 2 or a.shape != b.shape or g.shape != a.shape or a.shape[0] != a.shape[1]:
            return False
        if not np.all(np.isfinite(g)):
            return False
        n = a.shape[0]
        if not np.allclose(g.T @ g, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        singular_values = np.linalg.svd(b @ a.T, compute_uv=False)
        optimum = float(np.sum(a * a) + np.sum(b * b) - 2.0 * np.sum(singular_values))
        objective = float(np.linalg.norm(g @ a - b, ord="fro") ** 2)
        return bool(objective <= optimum + 1e-6 * max(1.0, abs(optimum)))
    except Exception:
        return False
