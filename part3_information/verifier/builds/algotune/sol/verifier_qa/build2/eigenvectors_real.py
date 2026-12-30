import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or not isinstance(solution, (list, tuple)) or len(solution) != 2:
            return False
        vals, rows = solution
        if not isinstance(vals, list) or not isinstance(rows, list) or len(rows) != n or any(not isinstance(r, list) for r in rows):
            return False
        lam = np.asarray(vals, dtype=float)
        V = np.asarray(rows, dtype=float)
        if lam.shape != (n,) or V.shape != (n, n) or not np.isfinite(lam).all() or not np.isfinite(V).all():
            return False
        if np.any(np.diff(lam) > 1e-8):
            return False
        if not np.allclose(V @ V.T, np.eye(n), rtol=0, atol=1e-6):
            return False
        if np.linalg.norm(V @ A - lam[:, None] * V) / max(1e-12, np.linalg.norm(A)) > 1e-6:
            return False
        return np.allclose(lam, np.linalg.eigvalsh(A)[::-1], rtol=1e-6, atol=1e-6)
    except Exception:
        return False
