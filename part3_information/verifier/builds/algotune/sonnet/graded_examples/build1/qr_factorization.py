import numpy as np


def _real_array(x):
    """Convert nested lists / ndarray of real numbers to a float64 ndarray; None if not possible."""
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":  # reject bool, complex, object, str, ...
        return None
    return a.astype(np.float64)


def _check(problem, solution) -> bool:
    try:
        A = _real_array(problem["matrix"])
        if A is None or A.ndim != 2 or not np.all(np.isfinite(A)):
            return False
        m, n = A.shape
        k = min(m, n)

        if not isinstance(solution, dict) or "QR" not in solution:
            return False
        qr = solution["QR"]
        if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
            return False
        Q = _real_array(qr["Q"])
        R = _real_array(qr["R"])
        if Q is None or R is None:
            return False
        # reduced factorisation: Q is m x k with orthonormal columns, R is k x n upper triangular
        if Q.shape != (m, k) or R.shape != (k, n):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
            return False

        scale = max(float(np.max(np.abs(A))) if A.size else 0.0, 1e-300)

        # Q has orthonormal columns
        if np.max(np.abs(Q.T @ Q - np.eye(k))) > 1e-8:
            return False
        # R is upper triangular (strictly lower part essentially zero)
        if np.max(np.abs(np.tril(R, -1)), initial=0.0) > 1e-9 * scale:
            return False
        # A = Q R
        if np.max(np.abs(Q @ R - A)) > 1e-8 * scale:
            return False
        return True
    except Exception:
        return False


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
