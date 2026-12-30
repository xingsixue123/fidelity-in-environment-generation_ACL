import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        k = int(problem["n_components"])
        if matrix.ndim != 2 or not 1 <= k <= min(matrix.shape):
            return False
        u = np.asarray(solution["U"], dtype=float)
        singular_values = np.asarray(solution["S"], dtype=float)
        v = np.asarray(solution["V"], dtype=float)
        rows, columns = matrix.shape
        if u.shape != (rows, k) or singular_values.shape != (k,) or v.shape != (columns, k):
            return False
        if not all(np.all(np.isfinite(x)) for x in (u, singular_values, v)):
            return False
        if np.any(singular_values < -1e-10):
            return False
        if not np.allclose(u.T @ u, np.eye(k), rtol=1e-5, atol=1e-6):
            return False
        if not np.allclose(v.T @ v, np.eye(k), rtol=1e-5, atol=1e-6):
            return False
        n_iter = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        ref_u, ref_s, ref_vt = randomized_svd(
            matrix, n_components=k, n_iter=n_iter, random_state=42
        )
        approximation = (u * singular_values) @ v.T
        reference = (ref_u * ref_s) @ ref_vt
        norm = max(1.0, float(np.linalg.norm(matrix)))
        error = float(np.linalg.norm(matrix - approximation))
        reference_error = float(np.linalg.norm(matrix - reference))
        return error <= reference_error + 1e-5 * norm + 1e-8
    except BaseException:
        return False
