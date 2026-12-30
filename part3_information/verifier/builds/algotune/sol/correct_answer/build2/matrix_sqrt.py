import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['matrix'], dtype=complex)
        x = np.asarray(solution['sqrtm']['X'], dtype=complex)
        n = a.shape[0]
        if x.shape != (n, n) or not np.isfinite(x).all():
            return False
        if np.linalg.norm(x @ x - a) > 1e-6 * max(1, np.linalg.norm(a)):
            return False
        # The principal branch has spectrum in the open right half-plane
        # for these generated matrices.
        return bool(np.min(np.linalg.eigvals(x).real) >= -1e-7)
    except BaseException:
        return False
