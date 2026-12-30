import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=complex)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or 'sqrtm' not in solution:
            return False
        sq = solution['sqrtm']
        if not isinstance(sq, dict) or 'X' not in sq:
            return False
        X = np.asarray(sq['X'], dtype=complex)
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False

        scale = max(1.0, float(np.linalg.norm(A, ord='fro')))
        if not np.allclose(X @ X, A, rtol=1e-6, atol=1e-8 * scale):
            return False

        # Principal square root: all eigenvalues have non-negative real part.
        ev = np.linalg.eigvals(X)
        if np.any(np.real(ev) < -1e-6 * max(1.0, float(np.max(np.abs(ev)) if ev.size else 1.0))):
            return False
        return True
    except Exception:
        return False
