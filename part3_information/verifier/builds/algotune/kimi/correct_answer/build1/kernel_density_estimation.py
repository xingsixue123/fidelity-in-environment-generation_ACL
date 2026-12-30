import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        actual = np.asarray(solution["log_density"], dtype=float)
        if X.ndim != 2 or queries.ndim != 2 or actual.shape != (len(queries),):
            return False
        if np.any(np.isnan(actual)):
            return False
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        model.fit(X)
        expected = model.score_samples(queries)
        for value, target in zip(actual, expected):
            if np.isneginf(target):
                if not np.isneginf(value):
                    return False
            elif not np.isfinite(value) or not np.isclose(value, target, rtol=2e-5, atol=2e-7):
                return False
        return True
    except Exception:
        return False
