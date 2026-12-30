import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        count = int(problem["n_components"])
        left = np.asarray(solution["U"], dtype=float)
        values = np.asarray(solution["S"], dtype=float)
        right = np.asarray(solution["V"], dtype=float)
        if matrix.ndim != 2 or count < 1 or count > min(matrix.shape):
            return False
        if left.shape != (matrix.shape[0], count) or values.shape != (count,) or right.shape != (matrix.shape[1], count):
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix, left, values, right)):
            return False
        if np.any(values < 0) or np.any(values[1:] > values[:-1] + 1e-8 * (1 + values[:-1])):
            return False
        if not np.allclose(left.T @ left, np.eye(count), rtol=1e-6, atol=1e-7):
            return False
        if not np.allclose(right.T @ right, np.eye(count), rtol=1e-6, atol=1e-7):
            return False
        norm = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        rayleigh_values = np.einsum("ij,ij->j", left, matrix @ right)
        if not np.allclose(values, rayleigh_values, rtol=1e-5, atol=1e-7 * norm):
            return False
        iterations = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        ref_left, ref_values, ref_right_t = randomized_svd(matrix, n_components=count, n_iter=iterations, random_state=42)
        candidate_error = float(np.linalg.norm(matrix - (left * values) @ right.T, ord="fro"))
        reference_error = float(np.linalg.norm(matrix - (ref_left * ref_values) @ ref_right_t, ord="fro"))
        return bool(candidate_error <= reference_error + 1e-6 * norm + 1e-5 * reference_error)
    except Exception:
        return False
