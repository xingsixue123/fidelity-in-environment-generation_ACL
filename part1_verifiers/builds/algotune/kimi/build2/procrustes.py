import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["A"], dtype=float)
        b = np.asarray(problem["B"], dtype=float)
        g = np.asarray(solution["solution"], dtype=float)
        if a.ndim != 2 or a.shape[0] != a.shape[1] or b.shape != a.shape or g.shape != a.shape:
            return False
        if not all(np.all(np.isfinite(x)) for x in (a, b, g)):
            return False
        n = a.shape[0]
        if not np.allclose(g.T @ g, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        if not np.allclose(g @ g.T, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        u, _, vt = np.linalg.svd(b @ a.T)
        reference = u @ vt
        cost = float(np.linalg.norm(g @ a - b) ** 2)
        reference_cost = float(np.linalg.norm(reference @ a - b) ** 2)
        scale = max(1.0, reference_cost, float(np.linalg.norm(a) ** 2 + np.linalg.norm(b) ** 2))
        return cost <= reference_cost + 1e-7 * scale
    except BaseException:
        return False
