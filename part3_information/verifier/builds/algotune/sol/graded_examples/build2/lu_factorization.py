import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        n = A.shape[0]
        data = solution['LU']
        P, L, U = (np.asarray(data[k], dtype=float) for k in ('P', 'L', 'U'))
        if any(x.shape != A.shape or not np.isfinite(x).all() for x in (P, L, U)):
            return False
        scale = max(1.0, np.linalg.norm(A, ord=np.inf))
        return bool(np.allclose(P.sum(axis=0), 1, atol=1e-8) and np.allclose(P.sum(axis=1), 1, atol=1e-8)
                    and np.all((abs(P) < 1e-8) | (abs(P - 1) < 1e-8))
                    and np.max(abs(np.triu(L, 1))) < 1e-8
                    and np.max(abs(np.diag(L) - 1)) < 1e-8
                    and np.max(abs(np.tril(U, -1))) < 1e-8
                    and np.linalg.norm(P @ L @ U - A, ord=np.inf) <= 1e-6 * scale)
    except Exception:
        return False
