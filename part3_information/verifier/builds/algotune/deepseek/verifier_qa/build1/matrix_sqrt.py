import numpy as np
import scipy.linalg


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or "matrix" not in problem:
            return False
        a = np.asarray(problem["matrix"], dtype=complex)
        if a.ndim != 2 or a.shape[0] != a.shape[1]:
            return False
        if not np.all(np.isfinite(a)):
            return False
        if not isinstance(solution, dict) or "sqrtm" not in solution:
            return False
        sqrtm = solution["sqrtm"]
        if not isinstance(sqrtm, dict) or "X" not in sqrtm:
            return False
        raw_x = sqrtm["X"]
        if not isinstance(raw_x, list):
            return False
        if len(raw_x) == 0:
            try:
                scipy.linalg.sqrtm(a, disp=False)
            except Exception:
                return True
            return False
        x = np.asarray(raw_x, dtype=complex)
        n = a.shape[0]
        if x.shape != (n, n) or not np.all(np.isfinite(x)):
            return False
        return bool(np.allclose(x @ x, a, rtol=1e-5, atol=1e-8))
    except Exception:
        return False
