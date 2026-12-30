import numpy as np


def _mat(x):
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":
        raise ValueError("numeric matrix expected")
    a = a.astype(np.float64)
    if a.ndim != 2 or not np.all(np.isfinite(a)):
        raise ValueError("bad matrix")
    return a


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=np.float64)
        if A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        m, n = A.shape
        k = min(m, n)
        if not isinstance(solution, dict) or "QR" not in solution:
            return False
        qr = solution["QR"]
        if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
            return False
        Q = _mat(qr["Q"])
        R = _mat(qr["R"])
        # reduced factorisation: Q is m x k with orthonormal columns, R is k x n upper triangular
        if Q.shape != (m, k) or R.shape != (k, n):
            return False

        if np.max(np.abs(Q.T @ Q - np.eye(k))) > 1e-8:
            return False
        scaleR = max(1.0, float(np.max(np.abs(R))))
        if k > 1 and np.max(np.abs(np.tril(R, -1))) > 1e-10 * scaleR:
            return False
        nA = float(np.linalg.norm(A))
        if float(np.linalg.norm(A - Q @ R)) > 1e-8 * max(1.0, nA):
            return False
        return True
    except Exception:
        return False
