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
        A = _real_matrix(problem["matrix"])
        if A is None:
            return False
        m, n = A.shape
        if not isinstance(solution, dict) or "QR" not in solution:
            return False
        qr = solution["QR"]
        if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
            return False
        Q = _real_matrix(qr["Q"])
        R = _real_matrix(qr["R"])
        if Q is None or R is None:
            return False
        p = min(m, n)
        # reduced QR: Q is m x p with orthonormal columns, R is p x n upper triangular.
        # (For the generated n x (n+1) matrices the 'complete' factorization has the same shapes.)
        if Q.shape != (m, p) or R.shape != (p, n):
            return False
        if np.max(np.abs(Q.T @ Q - np.eye(p))) > 1e-8:
            return False
        scale_R = max(1.0, float(np.max(np.abs(R))))
        if p > 1 and np.max(np.abs(np.tril(R, -1))) > 1e-10 * scale_R:
            return False
        fro_A = float(np.linalg.norm(A))
        if float(np.linalg.norm(Q @ R - A)) > 1e-8 * max(1.0, fro_A):
            return False
        return True
    except Exception:
        return False
