import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem["data_points"], dtype=float)
        xq = np.asarray(problem["query_points"], dtype=float)
        kernel = str(problem["kernel"])
        bandwidth = float(problem["bandwidth"])
        if x.ndim != 2 or xq.ndim != 2 or x.shape[1] != xq.shape[1] or len(x) == 0:
            return False
        if not (np.all(np.isfinite(x)) and np.all(np.isfinite(xq))):
            return False
        if not np.isfinite(bandwidth) or bandwidth <= 0:
            return False
        if not isinstance(solution, dict):
            return False
        values = np.asarray(solution["log_density"], dtype=float).ravel()
        if values.shape != (len(xq),):
            return False
        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth).fit(x)
        expected = kde.score_samples(xq)
        for a, b in zip(values, expected):
            if np.isneginf(b):
                if not (np.isneginf(a) or a < -1e12):
                    return False
            elif np.isposinf(b):
                if not np.isposinf(a):
                    return False
            elif np.isnan(b):
                if not np.isnan(a):
                    return False
            else:
                if not np.isfinite(a):
                    return False
                if abs(a - b) > 1e-5 * max(1.0, abs(b)) + 1e-6:
                    return False
        return True
    except Exception:
        return False
