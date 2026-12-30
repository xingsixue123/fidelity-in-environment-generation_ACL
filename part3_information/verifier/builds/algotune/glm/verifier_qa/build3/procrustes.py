import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        a = np.asarray(problem["A"], dtype=float)
        b = np.asarray(problem["B"], dtype=float)
        if a.ndim != 2 or b.shape != a.shape or a.shape[0] != a.shape[1]:
            return False
        answer = np.asarray(solution["solution"], dtype=float)
        if answer.shape != a.shape or not np.all(np.isfinite(answer)):
            return False
        if np.max(np.abs(answer.T @ answer - np.eye(a.shape[0]))) > 1e-5:
            return False
        u, _, vt = np.linalg.svd(b @ a.T)
        reference = u @ vt
        return np.allclose(answer, reference, rtol=1e-5, atol=1e-5)
    except Exception:
        return False
