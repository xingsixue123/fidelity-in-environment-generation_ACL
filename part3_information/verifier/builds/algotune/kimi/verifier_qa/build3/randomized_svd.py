import numpy as np


def _check(problem, solution):
    if not isinstance(solution, dict) or any(key not in solution for key in ('U', 'S', 'V')):
        return False
    A = np.asarray(problem['matrix'], dtype=float)
    if A.ndim != 2 or not np.all(np.isfinite(A)):
        return False
    n, m = A.shape
    k = int(problem['n_components'])
    if k < 1 or k > min(n, m):
        return False
    U = np.asarray(solution['U'], dtype=float)
    S = np.asarray(solution['S'], dtype=float)
    V = np.asarray(solution['V'], dtype=float)
    if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
        return False
    if not all(np.all(np.isfinite(x)) for x in (U, S, V)):
        return False
    if np.any(S < 0) or np.any(np.diff(S) > 0):
        return False
    if not np.allclose(U.T @ U, np.eye(k), rtol=0, atol=1e-5):
        return False
    if not np.allclose(V.T @ V, np.eye(k), rtol=0, atol=1e-5):
        return False
    matrix_type = problem.get('matrix_type', 'low_rank')
    multiplier = {'ill_conditioned': 2.0, 'sparse': 1.5, 'low_rank': 0.8}.get(matrix_type, 1.0)
    tolerance = 0.5 * multiplier
    tolerance *= 1 + max(n, m) / 2000.0
    tolerance *= 1 + 2 * (1 - k / min(n, m))
    tolerance = min(0.9, tolerance)
    approximation = U @ (S[:, None] * V.T)
    error = np.linalg.norm(A - approximation, 'fro') / max(1.0, np.linalg.norm(A, 'fro'))
    return bool(error <= tolerance)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
