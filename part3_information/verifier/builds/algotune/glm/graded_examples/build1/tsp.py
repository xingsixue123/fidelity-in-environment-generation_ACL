import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        distance = np.asarray(problem, dtype=float)
        tour = np.asarray(solution)
        n = len(distance)
        if distance.ndim != 2 or distance.shape != (n, n) or not np.all(np.isfinite(distance)) or np.any(distance < 0):
            return False
        if tour.ndim != 1 or len(tour) != n + 1 or tour.dtype.kind not in "iu":
            return False
        if tour[0] != 0 or tour[-1] != 0 or np.unique(tour[:-1]).size != n or np.any(tour < 0) or np.any(tour >= n):
            return False
        return True
    except Exception:
        return False
