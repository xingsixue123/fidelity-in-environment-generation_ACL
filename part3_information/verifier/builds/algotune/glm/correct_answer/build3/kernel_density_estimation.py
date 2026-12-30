import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bandwidth = float(problem["bandwidth"])
        log_density = np.asarray(solution["log_density"], dtype=float)
    except Exception:
        return False

    try:
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1]:
            return False
        if len(data) == 0 or bandwidth <= 0 or not np.isfinite(bandwidth):
            return False
        if not (np.isfinite(data).all() and np.isfinite(queries).all()):
            return False
        if log_density.shape != (len(queries),):
            return False
        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        kde.fit(data)
        reference = kde.score_samples(queries)
        finite = np.isfinite(reference)
        if not np.all(finite == np.isfinite(log_density)):
            return False
        if np.any(finite):
            difference = np.abs(log_density[finite] - reference[finite])
            tolerance = 1e-5 + 1e-5 * np.abs(reference[finite])
            if np.any(difference > tolerance):
                return False
        if np.any(log_density[~finite] != -np.inf):
            return False
        return True
    except Exception:
        return False
