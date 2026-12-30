import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem["matrix"], dtype=float)
        if a.ndim != 2 or a.shape[0] != a.shape[1] or a.shape[0] == 0:
            return False
        if not np.all(np.isfinite(a)):
            return False
        n = a.shape[0]
        if not isinstance(solution, dict) or "LU" not in solution:
            return False
        lu = solution["LU"]
        if not isinstance(lu, dict):
            return False
        p = np.asarray(lu["P"], dtype=float)
        l = np.asarray(lu["L"], dtype=float)
        u = np.asarray(lu["U"], dtype=float)
        if p.shape != (n, n) or l.shape != (n, n) or u.shape != (n, n):
            return False
        if not (np.all(np.isfinite(p)) and np.all(np.isfinite(l)) and np.all(np.isfinite(u))):
            return False
        if np.any(np.abs(p - np.round(p)) > 1e-7):
            return False
        if not (np.allclose(p.sum(axis=0), 1.0, rtol=0.0, atol=1e-7)
                and np.allclose(p.sum(axis=1), 1.0, rtol=0.0, atol=1e-7)):
            return False
        scale = max(1.0, float(np.linalg.norm(a, "fro")))
        if np.linalg.norm(np.tril(l, -1) + np.diag(np.diag(l)) - l, "fro") > 1e-7 * scale:
            return False
        if np.linalg.norm(np.triu(u) - u, "fro") > 1e-7 * scale:
            return False
        if not np.allclose(np.diag(l), 1.0, rtol=0.0, atol=1e-7):
            return False
        residual = a - p @ l @ u
        return np.linalg.norm(residual, "fro") <= 1e-6 * scale
    except Exception:
        return False
