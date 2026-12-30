import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        n, m = A.shape
        k = problem['n_components']
        U = np.asarray(solution['U'], dtype=float)
        S = np.asarray(solution['S'], dtype=float)
        V = np.asarray(solution['V'], dtype=float)
        if U.shape != (n, k) or V.shape != (m, k) or S.shape != (k,):
            return False
        if not all(np.isfinite(v).all() for v in (U, S, V)) or np.any(S < -1e-9) or np.any(np.diff(S) > 1e-8):
            return False
        if np.linalg.norm(U.T @ U - np.eye(k), ord='fro') > 1e-4 or np.linalg.norm(V.T @ V - np.eye(k), ord='fro') > 1e-4:
            return False
        if np.linalg.norm(U.T @ A @ V - np.diag(S), ord='fro') > 1e-5 * max(1.0, np.linalg.norm(S)):
            return False
        U0, s0, Vt0 = randomized_svd(A, n_components=k,
                                      n_iter=10 if problem.get('matrix_type') == 'ill_conditioned' else 5,
                                      random_state=42)
        ref_err = np.linalg.norm(A - (U0 * s0) @ Vt0, ord='fro')
        err = np.linalg.norm(A - (U * S) @ V.T, ord='fro')
        return bool(err <= ref_err + 0.12 * max(1.0, np.linalg.norm(A, ord='fro')))
    except Exception:
        return False
