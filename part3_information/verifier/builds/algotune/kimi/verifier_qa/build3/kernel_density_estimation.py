import numpy as np
from sklearn.neighbors import KernelDensity


def _check(problem, solution):
    if not isinstance(solution, dict) or 'log_density' not in solution:
        return False
    X = np.asarray(problem['data_points'], dtype=float)
    queries = np.asarray(problem['query_points'], dtype=float)
    bandwidth = float(problem['bandwidth'])
    kernel = problem['kernel']
    if X.ndim != 2 or queries.ndim != 2 or X.shape[1] != queries.shape[1] or len(X) == 0 or bandwidth <= 0:
        return False
    model = KernelDensity(kernel=kernel, bandwidth=bandwidth)
    model.fit(X)
    reference = np.asarray(model.score_samples(queries), dtype=float)
    answer = np.asarray(solution['log_density'], dtype=float)
    if answer.shape != reference.shape:
        return False
    finite_reference = np.isfinite(reference)
    if not np.array_equal(np.isfinite(answer), finite_reference):
        return False
    if not np.any(finite_reference):
        return True
    return bool(np.all(np.abs(answer[finite_reference] - reference[finite_reference]) <= 1e-6 + 1e-4 * np.abs(reference[finite_reference])))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
