import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or "log_density" not in solution:
            return False
        X = np.asarray(problem["data_points"], dtype=float)
        Q = np.asarray(problem["query_points"], dtype=float)
        answer = np.asarray(solution["log_density"], dtype=float)
        if X.ndim != 2 or Q.ndim != 2 or X.shape[1] != Q.shape[1] or answer.shape != (len(Q),):
            return False
        if len(Q) == 0:
            return True
        kde = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        kde.fit(X)
        reference = kde.score_samples(Q)
        finite_reference = np.isfinite(reference)
        if not np.isfinite(answer[finite_reference]).all() or np.isfinite(answer[~finite_reference]).any():
            return False
        error = np.abs(answer[finite_reference] - reference[finite_reference])
        return bool(np.all(error <= 1e-6 + 1e-4 * np.abs(reference[finite_reference])))
    except Exception:
        return False
