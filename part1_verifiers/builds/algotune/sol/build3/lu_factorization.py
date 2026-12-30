import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        n = A.shape[0]
        data = solution['LU']
        if any(np.asarray(data[k]).dtype.kind not in 'biuf' for k in ('P', 'L', 'U')):
            return False
        P, L, U = (np.asarray(data[k], dtype=float) for k in ('P', 'L', 'U'))
        if A.shape != (n, n) or any(x.shape != (n, n) or not np.isfinite(x).all() for x in (P, L, U)):
            return False
        tol = 1e-7
        return (np.allclose(P @ P.T, np.eye(n), atol=tol)
                and np.allclose(P.sum(axis=0), 1, atol=tol)
                and np.allclose(P.sum(axis=1), 1, atol=tol)
                and np.allclose(P, np.round(P), atol=tol)
                and np.allclose(L, np.tril(L), atol=tol)
                and np.allclose(np.diag(L), 1, atol=tol)
                and np.allclose(U, np.triu(U), atol=tol)
                and np.linalg.norm(P @ L @ U - A) <= tol * max(1, np.linalg.norm(A)))
    except Exception:
        return False
