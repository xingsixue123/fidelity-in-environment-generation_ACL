import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        left = np.asarray(problem["A"], dtype=float)
        right = np.asarray(problem["B"], dtype=float)
        transform = np.asarray(solution["solution"], dtype=float)
        if left.ndim != 2 or left.shape != right.shape or transform.shape != left.shape:
            return False
        if not all(np.all(np.isfinite(value)) for value in (left, right, transform)):
            return False
        size = left.shape[0]
        if left.shape[1] != size or not np.allclose(transform.T @ transform, np.eye(size), rtol=2e-6, atol=2e-7):
            return False
        singular_values = np.linalg.svd(right @ left.T, compute_uv=False)
        optimal = float(np.sum(left * left) + np.sum(right * right) - 2.0 * np.sum(singular_values))
        objective = float(np.linalg.norm(transform @ left - right, ord="fro") ** 2)
        return bool(objective <= optimal + 2e-6 * max(1.0, abs(optimal), float(np.sum(right * right))))
    except BaseException:
        return False
