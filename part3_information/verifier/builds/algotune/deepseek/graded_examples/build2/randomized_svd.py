import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        k = int(problem['n_components'])
        if A.ndim != 2 or k < 1:
            return False
        n, m = A.shape
        if k > min(n, m):
            return False
        if not isinstance(solution, dict) or not all(key in solution for key in ('U', 'S', 'V')):
            return False
        U = np.asarray(solution['U'], dtype=float)
        S = np.asarray(solution['S'], dtype=float).reshape(-1)
        V = np.asarray(solution['V'], dtype=float)
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(S)) and np.all(np.isfinite(V))):
            return False
        if np.any(S < -1e-10) or np.any(S[:-1] - S[1:] < -1e-8):
            return False
        if not np.allclose(U.T @ U, np.eye(k), rtol=1e-4, atol=1e-5):
            return False
        if not np.allclose(V.T @ V, np.eye(k), rtol=1e-4, atol=1e-5):
            return False

        normA = float(np.linalg.norm(A))
        if normA == 0.0:
            return bool(np.max(S) <= 1e-9)
        rec = (U * S[None, :]) @ V.T
        err = float(np.linalg.norm(A - rec))
        if not np.isfinite(err) or err > 0.999 * normA:
            return False

        # The result may be approximate, but it should either capture a large
        # fraction of the energy or be close to the optimal rank-k residual.
        mtype = problem.get('matrix_type', 'low_rank')
        if mtype == 'low_rank':
            return err <= 0.5 * normA
        sv = np.linalg.svd(A, compute_uv=False)
        opt_err = float(np.sqrt(max(0.0, float(np.sum(sv * sv)) - float(np.sum(sv[:k] * sv[:k])))))
        return err <= 1.5 * opt_err + 0.05 * normA + 1e-9
    except Exception:
        return False
