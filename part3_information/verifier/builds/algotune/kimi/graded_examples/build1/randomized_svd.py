import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        u = np.asarray(solution["U"], dtype=float)
        s = np.asarray(solution["S"], dtype=float)
        v = np.asarray(solution["V"], dtype=float)
        k = int(problem["n_components"])
        if matrix.ndim != 2 or u.shape != (matrix.shape[0], k) or s.shape != (k,) or v.shape != (matrix.shape[1], k):
            return False
        if not all(np.all(np.isfinite(a)) for a in (u, s, v)):
            return False
        if np.any(s < -1e-8) or np.any(np.diff(s) > 1e-7 * max(1.0, float(np.max(np.abs(s), initial=0.0)))):
            return False
        if not np.allclose(u.T @ u, np.eye(k), rtol=1e-4, atol=1e-5):
            return False
        if not np.allclose(v.T @ v, np.eye(k), rtol=1e-4, atol=1e-5):
            return False
        iterations = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        reference_u, reference_s, reference_vt = randomized_svd(matrix, n_components=k, n_iter=iterations, random_state=42)
        reference_error = float(np.linalg.norm(matrix - (reference_u * reference_s) @ reference_vt, ord="fro"))
        error = float(np.linalg.norm(matrix - (u * s) @ v.T, ord="fro"))
        norm = float(np.linalg.norm(matrix, ord="fro"))
        if not np.allclose(matrix.T @ u, v * s, rtol=1e-3, atol=1e-5 * max(1.0, norm)):
            return False
        significant = reference_s > 1e-10 * max(1.0, float(np.max(reference_s, initial=0.0)))
        if np.any(s[significant] < 0.2 * reference_s[significant]) or np.any(s[significant] > 1.5 * reference_s[significant]):
            return False
        return bool(error <= reference_error + 1e-5 * max(1.0, norm) + 0.25 * norm)
    except Exception:
        return False
