import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        if k <= 0 or k > min(n, m):
            return False
        if not isinstance(solution, dict):
            return False
        for key in ("U", "S", "V"):
            if key not in solution:
                return False
        U = np.asarray(solution["U"], dtype=float)
        S = np.asarray(solution["S"], dtype=float)
        V = np.asarray(solution["V"], dtype=float)
        if U.shape != (n, k) or S.shape != (k,) or V.shape != (m, k):
            return False
        if not (np.all(np.isfinite(U)) and np.all(np.isfinite(S)) and np.all(np.isfinite(V))):
            return False
        if np.any(S < 0):
            return False
        # Singular values are non-increasing.
        if np.any(np.diff(S) > 1e-8 * np.maximum(1.0, np.abs(S[:-1]))):
            return False
        # Orthonormal columns.
        if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-4:
            return False
        if np.max(np.abs(V.T @ V - np.eye(k))) > 1e-4:
            return False

        nrm = float(np.linalg.norm(A, "fro"))
        if nrm == 0:
            return bool(np.all(np.abs(S) <= 1e-8))
        err = float(np.linalg.norm(A - (U * S[None, :]) @ V.T, "fro"))
        try:
            sv = np.linalg.svd(A, compute_uv=False)
            opt = float(np.sqrt(np.sum(sv[k:] ** 2)))
        except np.linalg.LinAlgError:
            opt = 0.0
        # Accept a good randomized approximation: within 10% of the norm, and
        # no more than 5% worse than the best possible rank-k residual.
        allowed = max(0.1 * nrm, 1.05 * opt)
        return bool(err <= allowed)
    except Exception:
        return False
