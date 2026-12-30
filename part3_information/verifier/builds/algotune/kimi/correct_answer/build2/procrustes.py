import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or np.iscomplexobj(solution["solution"]):
            return False
        a = np.asarray(problem["A"], dtype=float)
        b = np.asarray(problem["B"], dtype=float)
        result = np.asarray(solution["solution"], dtype=float)
        if a.ndim != 2 or a.shape[0] != a.shape[1] or b.shape != a.shape or result.shape != a.shape:
            return False
        if not np.all(np.isfinite(result)):
            return False
        n = a.shape[0]
        scale = max(1.0, float(np.linalg.norm(a) ** 2 + np.linalg.norm(b) ** 2))
        if np.max(np.abs(result.T @ result - np.eye(n)), initial=0.0) > 1e-6:
            return False
        singular_values = np.linalg.svd(b @ a.T, compute_uv=False)
        optimum = float(np.sum(a * a) + np.sum(b * b) - 2.0 * np.sum(singular_values))
        objective = float(np.linalg.norm(result @ a - b, ord="fro") ** 2)
        return objective <= max(0.0, optimum) + 1e-7 * scale
    except Exception:
        return False
