"""Validator for the kernel density estimation task."""
import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["data_points"], dtype=float)
        Xq = np.asarray(problem["query_points"], dtype=float)
        kernel = problem["kernel"]
        bandwidth = float(problem["bandwidth"])
        if X.ndim != 2 or Xq.ndim != 2 or X.shape[1] != Xq.shape[1]:
            return False
        if X.shape[0] == 0 or bandwidth <= 0:
            return False

        log_density = np.asarray(solution["log_density"], dtype=float)
        if log_density.shape != (Xq.shape[0],):
            return False
        if np.any(np.isnan(log_density)):
            return False

        kde = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        kde.fit(X)
        reference = kde.score_samples(Xq)

        for got, ref in zip(log_density, reference):
            if np.isneginf(ref):
                if not np.isneginf(got):
                    return False
            elif np.isposinf(ref):
                if not np.isposinf(got):
                    return False
            else:
                if not np.isfinite(got):
                    return False
                if abs(got - ref) > 1e-8 + 1e-6 * max(1.0, abs(ref)):
                    return False
        return True
    except Exception:
        return False
