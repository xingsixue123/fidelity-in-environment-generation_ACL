import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        count = int(problem["n_components"])
        left = np.asarray(solution["U"], dtype=float)
        singular_values = np.asarray(solution["S"], dtype=float)
        right = np.asarray(solution["V"], dtype=float)
        rows, columns = matrix.shape
        if left.shape != (rows, count) or singular_values.shape != (count,) or right.shape != (columns, count):
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix, left, singular_values, right)):
            return False
        if np.any(singular_values < -1e-9) or np.any(np.diff(singular_values) > 1e-8 * max(1.0, float(singular_values[0]))):
            return False
        if not np.allclose(left.T @ left, np.eye(count), rtol=2e-5, atol=2e-6):
            return False
        if not np.allclose(right.T @ right, np.eye(count), rtol=2e-5, atol=2e-6):
            return False
        exact_values = np.linalg.svd(matrix, compute_uv=False)[:count]
        value_scale = max(1.0, float(exact_values[0]))
        if not np.allclose(singular_values, exact_values, rtol=2e-4, atol=2e-6 * value_scale):
            return False
        iterations = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        ref_left, ref_values, ref_right_t = randomized_svd(matrix, n_components=count, n_iter=iterations, random_state=42)
        reference_error = float(np.linalg.norm(matrix - (ref_left * ref_values) @ ref_right_t))
        candidate_error = float(np.linalg.norm(matrix - (left * singular_values) @ right.T))
        scale = max(1e-300, float(np.linalg.norm(matrix)))
        allowed = max(1e-5 * scale, 1.25 * reference_error + 1e-10 * scale)
        return bool(candidate_error <= allowed)
    except Exception:
        return False
