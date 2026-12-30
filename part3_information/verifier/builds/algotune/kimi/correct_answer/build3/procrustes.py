import numpy as np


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
        a_matrix = np.asarray(problem["A"], dtype=float)
        b_matrix = np.asarray(problem["B"], dtype=float)
        transform = _as_real(solution["solution"])
        if a_matrix.ndim != 2 or a_matrix.shape != b_matrix.shape or transform.shape != a_matrix.shape:
            return False
        if not all(np.all(np.isfinite(array)) for array in (a_matrix, b_matrix, transform)):
            return False
        n = a_matrix.shape[0]
        if np.linalg.norm(transform.T @ transform - np.eye(n), ord="fro") > 1e-7 * max(1.0, np.sqrt(n)):
            return False
        singular_values = np.linalg.svd(b_matrix @ a_matrix.T, compute_uv=False)
        optimum = float(np.sum(a_matrix * a_matrix) + np.sum(b_matrix * b_matrix) - 2.0 * np.sum(singular_values))
        objective = float(np.linalg.norm(transform @ a_matrix - b_matrix, ord="fro") ** 2)
        scale = max(1.0, float(np.sum(a_matrix * a_matrix) + np.sum(b_matrix * b_matrix)))
        return bool(objective <= optimum + 1e-8 * scale)
    except Exception:
        return False
