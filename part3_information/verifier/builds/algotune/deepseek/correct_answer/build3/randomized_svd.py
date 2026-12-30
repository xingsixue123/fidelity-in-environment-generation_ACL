import numpy as np
from sklearn.utils.extmath import randomized_svd


def _recon_error2(A, U, S, V):
    fro2 = float(np.sum(A * A))
    cross = float(np.sum(np.diag((U.T @ A) @ V) * S))
    val = fro2 - 2.0 * cross + float(np.sum(S * S))
    return max(val, 0.0)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = np.asarray(problem['matrix'], dtype=float)
        k = int(problem['n_components'])
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        if k <= 0 or k > min(n, m):
            return False
        U = np.asarray(solution['U'], dtype=float)
        S = np.asarray(solution['S'], dtype=float).ravel()
        V = np.asarray(solution['V'], dtype=float)
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(S)) and np.all(np.isfinite(V))):
            return False
        if np.any(S < -1e-9):
            return False
        for i in range(k - 1):
            if S[i] < S[i + 1] - 1e-7 * (1.0 + abs(S[i])):
                return False
        if not np.allclose(U.T @ U, np.eye(k), atol=1e-5, rtol=0.0):
            return False
        if not np.allclose(V.T @ V, np.eye(k), atol=1e-5, rtol=0.0):
            return False

        err2 = _recon_error2(A, U, S, V)

        # The reference is an approximate randomized SVD.  Accept any answer
        # whose reconstruction is at least as good as that reference (up to
        # numerical tolerance); this includes exact/truncated SVD answers.
        n_iter = 10 if problem.get('matrix_type') == 'ill_conditioned' else 5
        Ur, Sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
        ref_err2 = _recon_error2(A, Ur, Sr, Vtr.T)
        fro2 = float(np.sum(A * A))
        tol = 1e-6 * (1.0 + fro2)
        return err2 <= ref_err2 + tol
    except Exception:
        return False
