import numpy as np
from sklearn.neighbors import KernelDensity


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or np.iscomplexobj(solution["log_density"]):
            return False
        data = np.asarray(problem["data_points"], dtype=float)
        queries = np.asarray(problem["query_points"], dtype=float)
        result = np.asarray(solution["log_density"], dtype=float)
        if result.shape != (len(queries),) or np.any(np.isnan(result)) or np.any(np.isposinf(result)):
            return False
        model = KernelDensity(kernel=problem["kernel"], bandwidth=float(problem["bandwidth"]))
        model.fit(data)
        expected = model.score_samples(queries)
        finite = np.isfinite(expected)
        if not np.all(np.isfinite(result[finite])):
            return False
        if not np.all(np.isneginf(result[~finite])):
            return False
        return bool(np.allclose(result[finite], expected[finite], rtol=1e-6, atol=1e-6))
    except Exception:
        return False
