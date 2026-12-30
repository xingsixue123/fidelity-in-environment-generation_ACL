import numpy as np


def _check(problem, solution):
    if not isinstance(solution, dict) or 'X' not in solution:
        return False
    A = np.asarray(problem['A'], dtype=float)
    X = np.asarray(solution['X'], dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or X.shape != A.shape:
        return False
    if not np.all(np.isfinite(A)) or not np.all(np.isfinite(X)):
        return False
    if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
        return False
    eigenvalues = np.linalg.eigvalsh((X + X.T) / 2)
    if np.min(eigenvalues, initial=0) < -1e-5:
        return False
    reference_values, reference_vectors = np.linalg.eig(A)
    reference_values = np.maximum(reference_values, 0)
    reference = reference_vectors @ np.diag(reference_values) @ reference_vectors.T
    if not np.all(np.isfinite(reference)):
        return False
    objective = float(np.sum((A - X) ** 2))
    reference_objective = float(np.sum(np.abs(A - reference) ** 2))
    return bool(objective <= reference_objective + 1e-5 * abs(reference_objective) + 1e-8)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
