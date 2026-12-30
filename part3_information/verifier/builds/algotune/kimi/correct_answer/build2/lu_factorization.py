import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution["LU"], dict):
            return False
        factors = solution["LU"]
        if any(np.iscomplexobj(factors[key]) for key in ("P", "L", "U")):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        p = np.asarray(factors["P"], dtype=float)
        lower = np.asarray(factors["L"], dtype=float)
        upper = np.asarray(factors["U"], dtype=float)
        n = matrix.shape[0]
        if matrix.shape != (n, n) or p.shape != (n, n) or lower.shape != (n, n) or upper.shape != (n, n):
            return False
        if not all(np.all(np.isfinite(x)) for x in (p, lower, upper)):
            return False
        permutation = np.zeros_like(p)
        permutation[np.arange(n), np.argmax(p, axis=1)] = 1.0
        if not np.allclose(p, permutation, rtol=0.0, atol=1e-8):
            return False
        if not np.allclose(p.sum(axis=0), 1.0, rtol=0.0, atol=1e-8) or not np.allclose(
            p.sum(axis=1), 1.0, rtol=0.0, atol=1e-8
        ):
            return False
        if not np.allclose(lower, np.tril(lower), rtol=0.0, atol=1e-9):
            return False
        if not np.allclose(np.diag(lower), 1.0, rtol=0.0, atol=1e-8):
            return False
        if not np.allclose(upper, np.triu(upper), rtol=0.0, atol=1e-9):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        return bool(np.allclose(matrix, p @ lower @ upper, rtol=1e-6, atol=1e-7 * scale))
    except Exception:
        return False
