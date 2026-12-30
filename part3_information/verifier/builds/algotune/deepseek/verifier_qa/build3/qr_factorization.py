import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem['matrix'], dtype=float)
        if A.ndim != 2:
            return False
        n_rows, n_cols = A.shape
        k = min(n_rows, n_cols)
        if k == 0:
            return True
        if not np.all(np.isfinite(A)):
            return False

        if not isinstance(solution, dict) or 'QR' not in solution:
            return False
        qr = solution['QR']
        if not isinstance(qr, dict) or 'Q' not in qr or 'R' not in qr:
            return False
        Q = np.asarray(qr['Q'], dtype=float)
        R = np.asarray(qr['R'], dtype=float)
        if Q.shape != (n_rows, k) or R.shape != (k, n_cols):
            return False
        if not (np.all(np.isfinite(Q)) and np.all(np.isfinite(R))):
            return False

        # ||Q^T Q - I|| <= 1e-6
        if np.max(np.abs(Q.T @ Q - np.eye(k))) > 1e-6:
            return False
        # ||Q R - A|| <= 1e-6
        if not np.allclose(Q @ R, A, rtol=1e-6, atol=1e-6):
            return False
        # R is upper triangular on its leading k x k block.
        if np.any(np.abs(np.tril(R[:, :k], -1)) > 1e-6):
            return False
        return True
    except Exception:
        return False
