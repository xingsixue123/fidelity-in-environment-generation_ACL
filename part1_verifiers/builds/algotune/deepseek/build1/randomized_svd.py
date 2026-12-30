import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if A.ndim != 2 or not np.all(np.isfinite(A)) or k <= 0 or k > min(A.shape):
            return False
        if not isinstance(solution, dict):
            return False
        U = np.asarray(solution["U"], dtype=float)
        S = np.asarray(solution["S"], dtype=float).reshape(-1)
        V = np.asarray(solution["V"], dtype=float)
        m, n = A.shape
        if U.shape != (m, k) or S.size != k or V.shape != (n, k):
            return False
        if not all(np.all(np.isfinite(x)) for x in (U, S, V)):
            return False
        if np.any(S < -1e-10) or np.any(np.diff(S) > 1e-9):
            return False
        if not np.allclose(U.T @ U, np.eye(k), rtol=0.0, atol=1e-6):
            return False
        if not np.allclose(V.T @ V, np.eye(k), rtol=0.0, atol=1e-6):
            return False

        n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
        scale = max(1.0, float(sr[0]) if len(sr) else 1.0)
        for j in range(k):
            if abs(S[j] - sr[j]) > 5e-4 * abs(sr[j]) + 2e-7 * scale:
                return False
        u_subspace_err = float(np.linalg.norm(U @ U.T - Ur @ Ur.T, ord="fro"))
        v_subspace_err = float(np.linalg.norm(V @ V.T - Vtr.T @ Vtr, ord="fro"))
        if max(u_subspace_err, v_subspace_err) <= 5e-3:
            return True

        rec = (U * S[None, :]) @ V.T
        err = float(np.linalg.norm(A - rec, ord="fro"))
        ref_rec = (Ur * sr[None, :]) @ Vtr
        ref_err = float(np.linalg.norm(A - ref_rec, ord="fro"))
        norm_a = float(np.linalg.norm(A, ord="fro"))
        return err <= 1.01 * ref_err + 1e-6 * max(1.0, norm_a)
    except Exception:
        return False
