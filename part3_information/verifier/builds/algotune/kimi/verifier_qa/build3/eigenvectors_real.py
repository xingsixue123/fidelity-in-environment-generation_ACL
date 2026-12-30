import numpy as np


def _check(problem, solution):
    if not isinstance(solution, (tuple, list)) or len(solution) != 2:
        return False
    A = np.asarray(problem, dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
        return False
    n = A.shape[0]
    raw_values, raw_vectors = solution
    if not isinstance(raw_vectors, list) or len(raw_vectors) != n or any(not isinstance(row, list) for row in raw_vectors):
        return False
    values = np.asarray(raw_values, dtype=float)
    vectors = np.asarray(raw_vectors, dtype=float)
    if values.shape != (n,) or vectors.shape != (n, n):
        return False
    if not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
        return False
    if np.any(np.diff(values) > 0):
        return False
    if not np.allclose(vectors @ vectors.T, np.eye(n), rtol=0, atol=1e-6):
        return False
    norm_A = np.linalg.norm(A, 'fro')
    scale = max(float(norm_A), 1e-12)
    for value, vector in zip(values, vectors):
        residual = A @ vector - value * vector
        if np.linalg.norm(residual) / scale > 1e-6:
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
