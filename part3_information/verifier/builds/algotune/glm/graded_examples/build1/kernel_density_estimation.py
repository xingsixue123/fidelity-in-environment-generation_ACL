import math

import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        submitted = np.asarray(solution["log_density"], dtype=float).ravel()
        bandwidth = float(problem["bandwidth"])
        kernel = str(problem["kernel"]).lower()
        n, d = data.shape
        if data.ndim != 2 or queries.ndim != 2 or data.shape[1] != queries.shape[1] or submitted.shape != (len(queries),):
            return False
        if bandwidth <= 0 or not np.all(np.isfinite(data)) or not np.all(np.isfinite(queries)):
            return False
        if len(queries) == 0:
            return True
        squared = ((queries[:, None, :] - data[None, :, :])**2).sum(axis=2) / (bandwidth**2)
        log_volume = (d / 2) * math.log(math.pi) - math.lgamma(d / 2 + 1)
        if kernel == "gaussian":
            values = np.exp(-0.5 * squared)
            normalizer = (2 * math.pi)**(d / 2)
        elif kernel == "tophat":
            values = squared <= 1 + 1e-10
            normalizer = math.exp(log_volume)
        elif kernel == "epanechnikov":
            values = np.maximum(0, 1 - squared)
            normalizer = math.exp(log_volume) * 2 / (d + 2)
        else:
            return False
        density = values.sum(axis=1) / (n * bandwidth**d * normalizer)
        expected = np.log(density)
        if not np.all(np.isfinite(expected)):
            return False
        return bool(np.max(np.abs(expected - submitted)) <= 2e-5 * max(1, float(np.max(np.abs(expected)))))
    except Exception:
        return False
