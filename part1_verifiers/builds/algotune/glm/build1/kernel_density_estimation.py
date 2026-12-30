import numpy as np
from sklearn.neighbors import KernelDensity

from _validator_utils import finite_array, numeric_array, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("log_density",)):
            return False
        data = finite_array(problem["data_points"])
        query = finite_array(problem["query_points"])
        bandwidth = float(problem["bandwidth"])
        kernel = problem["kernel"]
        if data is None or query is None or data.ndim != 2 or query.ndim != 2 or data.shape[1] != query.shape[1]:
            return False
        if not np.isfinite(bandwidth) or bandwidth <= 0:
            return False
        model = KernelDensity(kernel=kernel, bandwidth=bandwidth)
        model.fit(data)
        expected = model.score_samples(query)
        result = numeric_array(solution["log_density"])
        if result is None or result.shape != expected.shape or np.any(np.isnan(result)):
            return False
        finite_mask = np.isfinite(expected)
        if np.any(np.isinf(expected[finite_mask])) or not np.all(np.isfinite(result[finite_mask])):
            return False
        if not np.array_equal(np.isinf(result), np.isinf(expected)):
            return False
        if not np.all(np.isfinite(expected)):
            return False
        if not np.all(np.isfinite(result)):
            return False
        tolerance = 1e-5 + 1e-5 * np.maximum(1.0, np.abs(expected))
        return bool(np.all(np.abs(result - expected) <= tolerance))
    except Exception:
        return False

