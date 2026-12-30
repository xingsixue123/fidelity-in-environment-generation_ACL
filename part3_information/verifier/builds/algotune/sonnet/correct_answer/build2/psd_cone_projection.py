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
        if A is None or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "X" not in solution:
            return False
        X = _real_matrix(solution["X"])
        if X is None or X.shape != (n, n):
            return False
        if n == 0:
            return True
        As = 0.5 * (A + A.T)
        normA = max(1.0, float(np.linalg.norm(As)))
        # X symmetric
        if np.max(np.abs(X - X.T)) > 1e-7 * normA:
            return False
        Xs = 0.5 * (X + X.T)
        # X positive semidefinite
        if float(np.linalg.eigvalsh(Xs)[0]) < -1e-7 * normA:
            return False
        # the projection is unique: X* = V max(L, 0) V^T
        w, V = np.linalg.eigh(As)
        Xref = (V * np.maximum(w, 0.0)) @ V.T
        if float(np.linalg.norm(Xs - Xref)) > 1e-7 * normA:
            return False
        return True
    except Exception:
        return False
