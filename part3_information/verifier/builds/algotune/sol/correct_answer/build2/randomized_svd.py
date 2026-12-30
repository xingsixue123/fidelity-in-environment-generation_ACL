import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem['matrix'], dtype=float)
        n, m = a.shape
        k = int(problem['n_components'])
        u = np.asarray(solution['U'], dtype=float)
        s = np.asarray(solution['S'], dtype=float)
        v = np.asarray(solution['V'], dtype=float)
        if u.shape != (n, k) or s.shape != (k,) or v.shape != (m, k):
            return False
        if not all(np.isfinite(z).all() for z in (u, s, v)):
            return False
        if np.any(s < -1e-8) or np.any(np.diff(s) > 1e-7):
            return False
        if not np.allclose(u.T @ u, np.eye(k), atol=1e-5, rtol=0) or not np.allclose(v.T @ v, np.eye(k), atol=1e-5, rtol=0):
            return False
        if np.linalg.norm(u.T @ a @ v - np.diag(s)) > 1e-4 * max(1, np.linalg.norm(a)):
            return False
        n_iter = 10 if problem.get('matrix_type') == 'ill_conditioned' else 5
        ur, sr, vr = randomized_svd(a, n_components=k, n_iter=n_iter, random_state=42)
        baseline = np.linalg.norm(a - (ur * sr) @ vr)
        residual = np.linalg.norm(a - (u * s) @ v.T)
        return bool(residual <= baseline * 1.02 + 1e-6 * max(1, np.linalg.norm(a)))
    except BaseException:
        return False
