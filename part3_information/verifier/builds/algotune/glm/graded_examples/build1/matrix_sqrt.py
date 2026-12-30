import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=complex)
        X = np.asarray(solution["sqrtm"]["X"], dtype=complex)
        if A.ndim != 2 or A.shape != (A.shape[0], A.shape[0]) or X.shape != A.shape:
            return False
        if not np.all(np.isfinite(A.real)) or not np.all(np.isfinite(A.imag)):
            return False
        if not np.all(np.isfinite(X.real)) or not np.all(np.isfinite(X.imag)):
            return False
        if np.min(np.linalg.eigvals(X).real) < -1e-7 * max(1, np.max(np.abs(np.linalg.eigvals(X)))):
            return False
        scale = max(1.0, float(np.max(np.abs(A))))
        return bool(np.max(np.abs(X @ X - A)) <= 1e-7 * scale)
    except Exception:
        return False
