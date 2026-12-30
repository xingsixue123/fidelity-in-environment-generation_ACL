import numpy as np


def _real(x):
    try:
        if isinstance(x, (str, bytes, dict)) or x is None:
            return None
        a = np.asarray(x)
        if a.dtype.kind not in "iuf":
            return None
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        n, m = A.shape
        k = int(problem["n_components"])
        if k < 1 or k > min(n, m):
            return False
        if not isinstance(solution, dict) or not all(key in solution for key in ("U", "S", "V")):
            return False
        U = _real(solution["U"])
        S = _real(solution["S"])
        V = _real(solution["V"])
        if U is None or S is None or V is None:
            return False
        if U.shape != (n, k) or V.shape != (m, k) or S.shape != (k,):
            return False
        # S: non-negative, descending
        s_scale = max(float(np.max(np.abs(S))), 1e-300)
        if np.any(S < -1e-12 * s_scale):
            return False
        if k > 1 and np.any(np.diff(S) > 1e-9 * s_scale):
            return False
        # orthonormal columns
        if np.max(np.abs(U.T @ U - np.eye(k))) > 1e-6 or np.max(np.abs(V.T @ V - np.eye(k))) > 1e-6:
            return False
        normA = float(np.linalg.norm(A))
        mtype = problem.get("matrix_type", "low_rank") if isinstance(problem, dict) else "low_rank"
        # best possible rank-k Frobenius error from the exact singular values
        sv = np.linalg.svd(A, compute_uv=False)
        e_opt = float(np.sqrt(np.sum(sv[k:] ** 2)))
        bound = e_opt
        if mtype != "low_rank":
            # for matrices without a spectral gap the randomized reference itself is not optimal:
            # allow the quality of the reference algorithm as well.
            try:
                from sklearn.utils.extmath import randomized_svd
                n_iter = 10 if mtype == "ill_conditioned" else 5
                Ur, sr, Vtr = randomized_svd(A, n_components=k, n_iter=n_iter, random_state=42)
                bound = max(bound, float(np.linalg.norm(A - (Ur * sr) @ Vtr)))
            except Exception:
                pass
        # the reported singular values must be accurate
        s_tol = (1e-5 if mtype == "low_rank" else 5e-2) * float(sv[0]) + 1e-12
        if np.any(np.abs(S - sv[:k]) > s_tol):
            return False
        err = float(np.linalg.norm(A - (U * S) @ V.T))
        # reconstruction within 1% of the optimal rank-k error (plus float noise)
        return bool(err <= bound * 1.01 + 1e-9 * max(normA, 1e-300))
    except Exception:
        return False
