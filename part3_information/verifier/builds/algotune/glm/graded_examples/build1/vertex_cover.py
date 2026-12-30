import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        cover = np.asarray(solution)
        n = A.shape[0]
        if A.ndim != 2 or A.shape != (n, n) or not np.all((A == 0) | (A == 1)):
            return False
        if cover.ndim != 1 or np.any(cover < 0) or np.any(cover >= n):
            return False
        cover = np.unique(np.asarray(cover, dtype=int))
        selected = np.zeros(n, dtype=bool)
        selected[cover] = True
        if np.any((A != 0) & ~selected[:, None] & ~selected[None, :]):
            return False
        return True
    except Exception:
        return False
