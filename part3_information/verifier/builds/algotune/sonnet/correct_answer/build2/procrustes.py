import numpy as np


def _real_matrix(x):
    try:
        if isinstance(x, (str, bytes, dict)) or x is None:
            return None
        a = np.asarray(x)
        if a.dtype.kind not in "iuf":
            return None
        a = a.astype(np.float64)
        if a.ndim != 2 or not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = _real_matrix(problem["A"])
        B = _real_matrix(problem["B"])
        if A is None or B is None or A.shape != B.shape or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        G = _real_matrix(solution["solution"])
        if G is None or G.shape != (n, n):
            return False
        # G must be orthogonal (G^T G = G G^T = I)
        if np.max(np.abs(G.T @ G - np.eye(n))) > 1e-6 or np.max(np.abs(G @ G.T - np.eye(n))) > 1e-6:
            return False
        M = B @ A.T
        U, s, Vt = np.linalg.svd(M)
        fa = float(np.sum(A * A))
        fb = float(np.sum(B * B))
        # optimal value of min ||G A - B||_F^2 over orthogonal G: ||A||^2 + ||B||^2 - 2 * ||B A^T||_*
        opt = fa + fb - 2.0 * float(np.sum(s))
        R = G @ A - B
        obj = float(np.sum(R * R))
        scale = max(1.0, fa + fb)
        # (a) the optimum is unique when M = B A^T is non-singular (G* = U V^T): compare directly -- the
        #     objective is flat to second order around G*, so it cannot be used to certify G to better than
        #     ~1e-3 on its own;
        # (b) otherwise (or as a fallback) the objective has to match the optimum to round-off level.
        if n > 0 and s[-1] > 1e-9 * s[0]:
            Gs = U @ Vt
            if float(np.linalg.norm(G - Gs)) <= 1e-5 and obj <= opt + 1e-9 * scale:
                return True
        return bool(obj <= opt + 1e-12 * scale)
    except Exception:
        return False
