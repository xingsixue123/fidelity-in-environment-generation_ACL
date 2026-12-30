import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        n = A.shape[0]
        obj = solution['LU']
        P,L,U = (np.asarray(obj[k], dtype=float) for k in ('P','L','U'))
        if any(M.shape != (n,n) or not np.all(np.isfinite(M)) for M in (P,L,U)):
            return False
        tol = 1e-7
        return (np.allclose(P @ P.T, np.eye(n), atol=tol, rtol=0)
                and np.allclose(P.sum(axis=0), 1, atol=tol, rtol=0)
                and np.allclose(P.sum(axis=1), 1, atol=tol, rtol=0)
                and np.all((abs(P) < tol) | (abs(P-1) < tol))
                and np.allclose(L, np.tril(L), atol=tol, rtol=0)
                and np.allclose(np.diag(L), 1, atol=tol, rtol=0)
                and np.allclose(U, np.triu(U), atol=tol, rtol=0)
                and np.linalg.norm(A-P@L@U) <= tol*max(1,np.linalg.norm(A)))
    except Exception:
        return False
