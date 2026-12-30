import math

import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        X = np.asarray(problem["data_points"], dtype=float)
        Xq = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bandwidth = float(problem["bandwidth"])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[1] != Xq.shape[1] or len(X) == 0:
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Xq)):
            return False
        if not isinstance(kernel, str) or bandwidth <= 0 or not math.isfinite(bandwidth):
            return False
        values = np.asarray(solution.get("log_density"), dtype=float)
        if values.shape != (len(Xq),) or np.any(np.isnan(values)) or np.any(np.isposinf(values)):
            return False

        model = KernelDensity(kernel=kernel, bandwidth=bandwidth).fit(X)
        expected = model.score_samples(Xq)
        for got, want in zip(values, expected):
            if math.isinf(want):
                if not (math.isinf(got) and got < 0):
                    return False
            else:
                if not math.isfinite(got):
                    return False
                if abs(got - want) > 1e-6 * max(1.0, abs(want)) + 1e-8:
                    return False
        return True
    except Exception:
        return False
