import numpy as np


def _check(problem, solution):
    if not isinstance(solution, dict) or not isinstance(solution.get('LU'), dict):
        return False
    factors = solution['LU']
    if any(key not in factors for key in ('P', 'L', 'U')):
        return False
    A = np.asarray(problem['matrix'], dtype=float)
    P = np.asarray(factors['P'], dtype=float)
    L = np.asarray(factors['L'], dtype=float)
    U = np.asarray(factors['U'], dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
        return False
    if not all(np.all(np.isfinite(M)) for M in (A, P, L, U)):
        return False
    if not np.allclose(P, np.round(P), rtol=0, atol=1e-8):
        return False
    if np.any((P < -1e-8) | (P > 1 + 1e-8)):
        return False
    if not np.allclose(P.sum(axis=0), 1, rtol=0, atol=1e-8) or not np.allclose(P.sum(axis=1), 1, rtol=0, atol=1e-8):
        return False
    if not np.allclose(P @ P.T, np.eye(n), rtol=0, atol=2e-8):
        return False
    if np.any(np.abs(np.triu(L, 1)) > 1e-8) or np.any(np.abs(np.tril(U, -1)) > 1e-8):
        return False
    return bool(np.allclose(P @ L @ U, A, rtol=1e-6, atol=1e-6))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
