import numpy as np
from sklearn.utils.extmath import randomized_svd


def _as_real(value):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    if array.dtype.kind not in "iuf":
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        count = int(problem["n_components"])
        left = _as_real(solution["U"])
        values = _as_real(solution["S"])
        right = _as_real(solution["V"])
        if matrix.ndim != 2 or left.shape != (matrix.shape[0], count) or values.shape != (count,) or right.shape != (matrix.shape[1], count):
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix, left, values, right)):
            return False
        if np.any(values < -1e-10) or np.any(np.diff(values) > 1e-9 * max(1.0, float(values[0]))):
            return False
        identity = np.eye(count)
        if np.linalg.norm(left.T @ left - identity, ord="fro") > 1e-6 * max(1.0, np.sqrt(count)):
            return False
        if np.linalg.norm(right.T @ right - identity, ord="fro") > 1e-6 * max(1.0, np.sqrt(count)):
            return False
        norm = float(np.linalg.norm(matrix, ord="fro"))
        if norm == 0.0:
            return bool(np.linalg.norm((left * values) @ right.T, ord="fro") <= 1e-8)
        error = float(np.linalg.norm(matrix - (left * values) @ right.T, ord="fro")) / norm
        iterations = 10 if problem.get("matrix_type") == "ill_conditioned" else 5
        ref_left, ref_values, ref_right_t = randomized_svd(matrix, n_components=count, n_iter=iterations, random_state=42)
        reference_error = float(np.linalg.norm(matrix - (ref_left * ref_values) @ ref_right_t, ord="fro")) / norm
        return bool(error <= max(1.1 * reference_error, reference_error + 1e-6))
    except Exception:
        return False
