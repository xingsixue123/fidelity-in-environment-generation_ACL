import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        P = np.asarray(solution['LU']['P'], dtype=float)
        L = np.asarray(solution['LU']['L'], dtype=float)
        U = np.asarray(solution['LU']['U'], dtype=float)
        n = A.shape[0]
        if A.shape != (n,n) or any(M.shape != (n,n) or not np.all(np.isfinite(M)) for M in (P,L,U)):
            return False
        I = np.eye(n)
        return bool(np.allclose(P @ P.T, I, atol=1e-7) and
                    np.allclose(P.sum(axis=0), 1, atol=1e-7) and np.allclose(P.sum(axis=1), 1, atol=1e-7) and
                    np.allclose(P, np.round(P), atol=1e-7) and
                    np.allclose(L, np.tril(L), atol=1e-7) and np.allclose(np.diag(L), 1, atol=1e-7) and
                    np.allclose(U, np.triu(U), atol=1e-7) and
                    np.linalg.norm(A-P@L@U, ord='fro') <= 1e-6 * max(1., np.linalg.norm(A,ord='fro')))
    except Exception:
        return False
