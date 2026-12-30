import numpy as np
from sklearn.utils.extmath import randomized_svd


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        if any(np.iscomplexobj(solution[key]) for key in ("U", "S", "V")):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        left = np.asarray(solution["U"], dtype=float)
        singular = np.asarray(solution["S"], dtype=float)
        right = np.asarray(solution["V"], dtype=float)
        count = int(problem["n_components"])
        if matrix.ndim != 2:
            return False
        rows, columns = matrix.shape
        if left.shape != (rows, count) or singular.shape != (count,) or right.shape != (columns, count):
            return False
        if not all(np.all(np.isfinite(value)) for value in (left, singular, right)):
            return False
        if np.any(singular < 0.0) or np.any(np.diff(singular) > 1e-8 * max(1.0, float(singular[0]))):
            return False
        if np.max(np.abs(left.T @ left - np.eye(count)), initial=0.0) > 2e-5:
            return False
        if np.max(np.abs(right.T @ right - np.eye(count)), initial=0.0) > 2e-5:
            return False
        iterations = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        ref_left, ref_singular, ref_right_t = randomized_svd(
            matrix, n_components=count, n_iter=iterations, random_state=42
        )
        scale = max(1.0, float(np.linalg.norm(matrix, ord="fro")))
        candidate_error = float(np.linalg.norm(matrix - (left * singular) @ right.T, ord="fro"))
        reference_error = float(
            np.linalg.norm(matrix - (ref_left * ref_singular) @ ref_right_t, ord="fro")
        )
        return candidate_error <= 1.05 * reference_error + 2e-6 * scale
    except Exception:
        return False
