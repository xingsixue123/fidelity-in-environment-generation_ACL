import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        n, m = A.shape
        k = int(problem['n_components'])
        if any(np.asarray(solution[z]).dtype.kind not in 'biuf' for z in ('U', 'S', 'V')):
            return False
        U = np.asarray(solution['U'], dtype=float)
        S = np.asarray(solution['S'], dtype=float)
        V = np.asarray(solution['V'], dtype=float)
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k) or not all(np.isfinite(z).all() for z in (U, S, V)):
            return False
        if np.any(S < -1e-8) or np.any(np.diff(S) > 1e-7 * max(1, np.linalg.norm(A))):
            return False
        if not np.allclose(U.T @ U, np.eye(k), atol=1e-5) or not np.allclose(V.T @ V, np.eye(k), atol=1e-5):
            return False
        approx = (U * S) @ V.T
        err = np.linalg.norm(A - approx)**2
        iters = 10 if problem.get('matrix_type') == 'ill_conditioned' else 5
        ru, rs, rvt = randomized_svd(A, n_components=k, n_iter=iters, random_state=42)
        referr = np.linalg.norm(A - (ru*rs) @ rvt)**2
        return bool(err <= referr + 1e-4 * max(1, np.linalg.norm(A)**2))
    except Exception:
        return False
