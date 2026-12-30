import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["A"], dtype=float)
        b = np.asarray(problem["B"], dtype=float)
        if a.ndim != 2 or a.shape != b.shape or a.shape[0] != a.shape[1]:
            return False
        if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
            return False
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        g = np.asarray(solution["solution"], dtype=float)
        n = a.shape[0]
        if g.shape != (n, n) or not np.all(np.isfinite(g)):
            return False
        if not (np.allclose(g.T @ g, np.eye(n), rtol=0.0, atol=1e-6)
                and np.allclose(g @ g.T, np.eye(n), rtol=0.0, atol=1e-6)):
            return False
        value = float(np.linalg.norm(g @ a - b, "fro") ** 2)
        u, _, vt = np.linalg.svd(b @ a.T, full_matrices=False)
        reference_g = u @ vt
        reference = float(np.linalg.norm(reference_g @ a - b, "fro") ** 2)
        return value <= reference * (1.0 + 1e-6) + 1e-7 * max(1.0, reference)
    except Exception:
        return False
