import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["data_points"], dtype=float)
        Q = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bandwidth = float(problem["bandwidth"])
        if X.ndim != 2 or Q.ndim != 2 or X.shape[1] != Q.shape[1]:
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Q)):
            return False
        if bandwidth <= 0 or not np.isfinite(bandwidth):
            return False
        if not isinstance(solution, dict):
            return False
        got = np.asarray(solution["log_density"], dtype=float).reshape(-1)
        if got.size != len(Q) or np.any(np.isnan(got)) or np.any(np.isposinf(got)):
            return False
        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        kde.fit(X)
        expected = np.asarray(kde.score_samples(Q), dtype=float)
        finite = np.isfinite(expected)
        if np.any(got[~finite] != expected[~finite]):
            return False
        return np.allclose(got[finite], expected[finite], rtol=1e-5, atol=1e-8)
    except Exception:
        return False
