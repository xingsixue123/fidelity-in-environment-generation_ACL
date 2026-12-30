import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=np.float64)
        k = int(problem["n_components"])
        if X.ndim != 2 or not np.all(np.isfinite(X)):
            return False
        m, d = X.shape
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        V = np.asarray(solution)
        if V.dtype.kind not in "iuf":
            return False
        V = V.astype(np.float64)
        if V.shape != (k, d) or not np.all(np.isfinite(V)):
            return False
        if k < 1 or k > min(m, d):
            return False
        # orthonormal rows
        if np.max(np.abs(V @ V.T - np.eye(k))) > 1e-6:
            return False
        Xc = X - X.mean(axis=0, keepdims=True)
        total = float(np.sum(Xc * Xc))
        # exact optimum of the maximisation: sum of squares of top-k singular values; equivalently the
        # minimal unexplained energy is the sum of the remaining squared singular values.
        s = np.linalg.svd(Xc, compute_uv=False)
        tail = float(np.sum(s[k:] ** 2))
        # unexplained energy of the subspace spanned by V (orthonormalised, so that tiny deviations from
        # orthonormality cannot inflate the captured variance)
        Q, _ = np.linalg.qr(V.T)
        Rm = Xc - (Xc @ Q) @ Q.T
        resid = float(np.sum(Rm * Rm))
        return bool(resid <= tail * (1.0 + 1e-4) + 1e-10 * total)
    except Exception:
        return False
