import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or "matrix" not in problem:
            return False
        if not isinstance(solution, dict) or "QR" not in solution:
            return False
        qr = solution["QR"]
        if not isinstance(qr, dict) or "Q" not in qr or "R" not in qr:
            return False
        a = np.asarray(problem["matrix"], dtype=float)
        q = np.asarray(qr["Q"], dtype=float)
        r = np.asarray(qr["R"], dtype=float)
        if a.ndim != 2 or a.shape[0] == 0 or a.shape[1] == 0:
            return False
        n, m = a.shape
        k = min(n, m)
        if q.shape != (n, k) or r.shape != (k, m):
            return False
        if not (np.all(np.isfinite(a)) and np.all(np.isfinite(q)) and np.all(np.isfinite(r))):
            return False
        if not np.allclose(q.T @ q, np.eye(k), rtol=0.0, atol=1e-6):
            return False
        if np.max(np.abs(q @ r - a)) > 1e-6:
            return False
        if np.max(np.abs(np.tril(r[:, :k], -1))) > 1e-6:
            return False
        return True
    except Exception:
        return False
