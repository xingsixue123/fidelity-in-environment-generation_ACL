import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        n = A.shape[0]
        d = solution['LU']
        P, L, U = (np.asarray(d[k], dtype=float) for k in ('P', 'L', 'U'))
        if A.shape != (n, n) or any(x.shape != (n, n) or not np.isfinite(x).all() for x in (P, L, U)):
            return False
        if not np.all((abs(P) <= 1e-8) | (abs(P - 1) <= 1e-8)):
            return False
        if not np.allclose(P.sum(axis=0), 1, atol=1e-8, rtol=0) or not np.allclose(P.sum(axis=1), 1, atol=1e-8, rtol=0):
            return False
        return (np.max(abs(np.triu(L, 1)), initial=0) <= 1e-8 and
                np.max(abs(np.tril(U, -1)), initial=0) <= 1e-8 and
                np.allclose(P @ L @ U, A, rtol=1e-6, atol=1e-6))
    except Exception:
        return False
