"""Validator for randomized_svd: U (n x k), S (k,), V (m x k) with A ~ U diag(S) V^T (rank-k truncated SVD).

Accepted iff shapes are right, U and V have orthonormal columns (1e-8), S is finite and non-negative, and the
Frobenius error of U diag(S) V^T is within a factor (1 + 1e-5) of the optimal rank-k error ||A - A_k||_F (Eckart-Young,
exact SVD) -- or, if the reference (sklearn randomized_svd, n_iter 5 / 10 for ill-conditioned) is itself less accurate
on a harder matrix type, within 1e-6 of the reference error. The order of the singular values is not enforced."""
import numpy as np


def is_solution(problem, solution):
    try:
        A = np.asarray(problem['matrix'], dtype=np.float64)
        k = int(problem['n_components'])
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        if k < 1 or k > min(n, m):
            return False
        if not isinstance(solution, dict) or not all(key in solution for key in ('U', 'S', 'V')):
            return False
        U = np.asarray(solution['U'])
        S = np.asarray(solution['S'])
        V = np.asarray(solution['V'])
        if any(a.dtype.kind not in 'fiu' for a in (U, S, V)):
            return False
        U, S, V = U.astype(np.float64), S.astype(np.float64), V.astype(np.float64)
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(S)) and np.all(np.isfinite(V))) or np.any(S < 0):
            return False
        if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-8 or np.max(np.abs(V.T @ V - np.eye(k))) > 1e-8:
            return False
        sv = np.linalg.svd(A, compute_uv=False)
        r_opt = float(np.sqrt(np.sum(sv[k:] ** 2)))
        r_sol = float(np.linalg.norm(A - (U * S) @ V.T))
        scale = float(np.linalg.norm(A))
        tol_abs = 1e-12 * scale
        if r_sol <= r_opt * (1.0 + 1e-5) + tol_abs:
            return True
        # reference accuracy (matters only for harder matrix types than the default low-rank one)
        from sklearn.utils.extmath import randomized_svd
        n_iter = 10 if problem.get('matrix_type') == 'ill_conditioned' else 5
        Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
        r_ref = float(np.linalg.norm(A - (Ur * sr) @ Vtr))
        return bool(r_sol <= r_ref * (1.0 + 1e-6) + tol_abs)
    except Exception:
        return False
