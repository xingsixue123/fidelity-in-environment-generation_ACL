import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        U = np.asarray(solution["U"], dtype=float)
        singular = np.asarray(solution["S"], dtype=float)
        V = np.asarray(solution["V"], dtype=float)
        if A.ndim != 2 or U.shape != (A.shape[0], k) or V.shape != (A.shape[1], k) or singular.shape != (k,):
            return False
        if not np.all(np.isfinite(U)) or not np.all(np.isfinite(V)) or not np.all(np.isfinite(singular)) or np.any(singular < -1e-8):
            return False
        if np.any(np.diff(singular) > 1e-7 * (1.0 + np.max(np.abs(singular)))):
            return False
        if k > 1 and np.max(np.abs(np.diff(singular))) < 0.5e-6 * (1.0 + np.max(np.abs(singular))):
            return False
        if not np.allclose(U.T @ U, np.eye(k), atol=2e-4, rtol=1e-4) or not np.allclose(V.T @ V, np.eye(k), atol=2e-4, rtol=1e-4):
            return False
        residual = float(np.linalg.norm(A - U @ np.diag(singular) @ V.T, ord="fro"))
        _, values, _ = np.linalg.svd(A, full_matrices=False)
        optimal = float(np.linalg.norm(values[min(k, len(values)):], ord=2))
        scale = max(1.0, float(np.linalg.norm(A, ord="fro")))
        return residual <= optimal + 5e-2 * scale
    except Exception:
        return False
