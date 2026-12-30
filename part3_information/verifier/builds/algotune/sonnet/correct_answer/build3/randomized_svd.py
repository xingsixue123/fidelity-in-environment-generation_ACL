"""Validator for randomized_svd: U (n x k), S (k,), V (m x k) with orthonormal columns in U and V, S non-negative and
non-increasing, and A ~ U diag(S) V^T with a Frobenius error within 1 + 1e-4 of the optimal rank-k error (Eckart-Young,
from the exact singular values).  This accepts exact truncated SVDs and randomized SVD with >= 1 power iteration, and
rejects sketches without power iteration / wrong rank / wrong singular vectors.  For matrix types whose spectrum does
not decay (not produced by the default generator), a result as accurate as sklearn's randomized_svd with the task's own
settings is accepted as well."""
import numpy as np


def _real_array(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US':
            return None
        if a.dtype.kind == 'O':
            a = np.array(x, dtype=np.float64)
        if a.dtype.kind == 'c':
            if np.any(a.imag != 0):
                return None
            a = a.real
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = _real_array(problem['matrix'])
        k = int(problem['n_components'])
        if A is None or A.ndim != 2 or k < 1:
            return False
        n, m = A.shape
        if k > min(n, m):
            return False
        if not isinstance(solution, dict) or not all(key in solution for key in ('U', 'S', 'V')):
            return False
        U = _real_array(solution['U'])
        S = _real_array(solution['S'])
        V = _real_array(solution['V'])
        if U is None or S is None or V is None:
            return False
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        I = np.eye(k)
        if np.max(np.abs(U.T @ U - I)) > 1e-8 or np.max(np.abs(V.T @ V - I)) > 1e-8:
            return False
        s0 = float(np.max(np.abs(S))) if k else 0.0
        if np.any(S < -1e-12 * max(s0, 1.0)):
            return False
        if k > 1 and np.any(np.diff(S) > 1e-9 * max(s0, 1.0)):
            return False
        sv = np.linalg.svd(A, compute_uv=False)
        fro2 = float(np.sum(sv ** 2))
        e_opt = float(np.sqrt(max(np.sum(sv[k:] ** 2), 0.0)))
        E = float(np.linalg.norm(A - (U * S[None, :]) @ V.T))
        slack = 1e-12 * np.sqrt(fro2)
        if E <= (1.0 + 1e-4) * e_opt + slack:
            return True
        mt = problem.get('matrix_type', 'low_rank') if isinstance(problem, dict) else 'low_rank'
        if mt != 'low_rank':
            from sklearn.utils.extmath import randomized_svd
            n_iter = 10 if mt == 'ill_conditioned' else 5
            Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
            E_ref = float(np.linalg.norm(A - (Ur * sr[None, :]) @ Vtr))
            return bool(E <= 1.0001 * E_ref + slack)
        return False
    except Exception:
        return False
