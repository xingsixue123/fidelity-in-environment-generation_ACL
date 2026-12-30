import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "solution" not in solution:
            return False
        a = np.asarray(problem["A"], dtype=float)
        b = np.asarray(problem["B"], dtype=float)
        g = np.asarray(solution["solution"], dtype=float)
        if a.ndim != 2 or a.shape != b.shape or a.shape[0] != a.shape[1] or a.shape[0] == 0:
            return False
        n = a.shape[0]
        if g.shape != (n, n) or not np.all(np.isfinite(g)):
            return False
        identity = np.eye(n)
        if not np.allclose(g.T @ g, identity, rtol=1e-5, atol=1e-5):
            return False
        if not np.allclose(g @ g.T, identity, rtol=1e-5, atol=1e-5):
            return False

        u, _, vt = np.linalg.svd(b @ a.T)
        reference = u @ vt
        return bool(np.allclose(g, reference, rtol=1e-5, atol=1e-5))
    except Exception:
        return False
