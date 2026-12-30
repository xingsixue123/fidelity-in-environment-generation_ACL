import numpy as np
from _validator_common import is_matrix


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        size = A.shape[0]
        inner = solution.get("LU")
        if not isinstance(inner, dict):
            return False
        P, L, U = inner.get("P"), inner.get("L"), inner.get("U")
        if not all(is_matrix(x, size, size) for x in (P, L, U)):
            return False
        P, L, U = map(lambda x: np.asarray(x, dtype=float), (P, L, U))
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
            return False
        if not np.all((np.abs(P) <= 1e-8) | (np.abs(P - 1) <= 1e-8)) or not np.allclose(np.sort(P.sum(axis=1)), 1, atol=1e-8) or not np.allclose(np.sort(P.sum(axis=0)), 1, atol=1e-8) or not np.allclose(P @ P.T, np.eye(size), atol=1e-6):
            return False
        if np.max(np.abs(np.triu(L, 1))) > 1e-8 or np.max(np.abs(np.tril(U, -1))) > 1e-8:
            return False
        return bool(np.allclose(P @ L @ U, A, rtol=1e-6, atol=1e-6))
    except Exception:
        return False
