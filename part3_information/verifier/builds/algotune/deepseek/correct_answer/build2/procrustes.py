import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["A"], dtype=float)
        b = np.asarray(problem["B"], dtype=float)
        if a.ndim != 2 or b.ndim != 2 or a.shape != b.shape:
            return False

        if not isinstance(solution, dict):
            return False
        if "solution" in solution:
            raw = solution["solution"]
        elif "G" in solution:
            raw = solution["G"]
        else:
            return False
        g = np.asarray(raw, dtype=float)
        if g.shape != a.shape or not np.all(np.isfinite(g)):
            return False

        identity = np.eye(a.shape[0])
        if not np.allclose(g.T @ g, identity, rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(g @ g.T, identity, rtol=1e-6, atol=1e-6):
            return False

        m = b @ a.T
        singular_values = np.linalg.svd(m, compute_uv=False)
        optimal = float(np.sum(a * a) + np.sum(b * b) - 2.0 * np.sum(singular_values))
        achieved = float(np.sum((g @ a - b) ** 2))
        scale = max(1.0, float(np.sum(a * a) + np.sum(b * b)))
        if achieved > optimal + 1e-6 * scale:
            return False
        return True
    except Exception:
        return False
