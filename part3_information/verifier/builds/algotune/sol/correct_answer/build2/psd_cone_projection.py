import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['A'], dtype=float)
        x = np.asarray(solution['X'], dtype=float)
        if x.shape != a.shape or not np.isfinite(x).all():
            return False
        w, v = np.linalg.eigh(a)
        optimum = (v * np.maximum(w, 0)) @ v.T
        return bool(np.linalg.norm(x - optimum) <= 1e-6 * max(1, np.linalg.norm(optimum)))
    except BaseException:
        return False
