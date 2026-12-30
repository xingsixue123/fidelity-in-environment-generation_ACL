import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or "matrix" not in problem:
            return False
        a = np.asarray(problem["matrix"], dtype=float)
        if a.ndim != 2 or a.shape[0] != a.shape[1] or a.shape[0] == 0:
            return False
        if not np.all(np.isfinite(a)):
            return False
        if not isinstance(solution, dict) or "LU" not in solution:
            return False
        lu = solution["LU"]
        if not isinstance(lu, dict) or any(k not in lu for k in ("P", "L", "U")):
            return False

        n = a.shape[0]
        p = np.asarray(lu["P"], dtype=float)
        l = np.asarray(lu["L"], dtype=float)
        u = np.asarray(lu["U"], dtype=float)
        if p.shape != (n, n) or l.shape != (n, n) or u.shape != (n, n):
            return False
        if not (np.all(np.isfinite(p)) and np.all(np.isfinite(l)) and np.all(np.isfinite(u))):
            return False

        p_round = np.rint(p)
        if np.max(np.abs(p - p_round)) > 1e-8:
            return False
        if np.any((p_round != 0.0) & (p_round != 1.0)):
            return False
        if not (np.all(np.sum(p_round, axis=0) == 1) and np.all(np.sum(p_round, axis=1) == 1)):
            return False
        if np.max(np.abs(np.triu(l, 1))) > 1e-8:
            return False
        if np.max(np.abs(np.tril(u, -1))) > 1e-8:
            return False
        if not np.allclose(p @ l @ u, a, rtol=1e-6, atol=1e-6):
            return False
        return True
    except Exception:
        return False
