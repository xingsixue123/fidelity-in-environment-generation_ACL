import numpy as np


def _check(problem, solution):
    if not isinstance(solution, dict) or not isinstance(solution.get('QR'), dict):
        return False
    factors = solution['QR']
    if 'Q' not in factors or 'R' not in factors:
        return False
    A = np.asarray(problem['matrix'], dtype=float)
    Q = np.asarray(factors['Q'], dtype=float)
    R = np.asarray(factors['R'], dtype=float)
    if A.ndim != 2:
        return False
    n, m = A.shape
    if Q.shape != (n, n) or R.shape != (n, m):
        return False
    if not all(np.all(np.isfinite(M)) for M in (A, Q, R)):
        return False
    if not np.allclose(Q.T @ Q, np.eye(n), rtol=0, atol=1e-6):
        return False
    if not np.allclose(Q @ R, A, rtol=0, atol=1e-6):
        return False
    leading = R[:, :n]
    return bool(np.all(np.abs(np.tril(leading, -1)) <= 1e-6))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
