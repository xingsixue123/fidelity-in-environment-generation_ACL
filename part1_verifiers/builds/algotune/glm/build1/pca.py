import numpy as np

from _validator_utils import finite_array, numeric_array


def is_solution(problem, solution) -> bool:
    try:
        X = finite_array(problem["X"])
        n_components = int(problem["n_components"])
        if X is None or X.ndim != 2 or n_components <= 0 or n_components > X.shape[1]:
            return False
        V = numeric_array(solution)
        if V is None or V.shape != (n_components, X.shape[1]) or not np.all(np.isfinite(V)):
            return False
        if not np.allclose(V @ V.T, np.eye(n_components), atol=1e-5, rtol=1e-5):
            return False
        centered = X - X.mean(axis=0)
        singular_values = np.linalg.svd(centered, compute_uv=False)
        submitted = np.linalg.norm(centered @ V.T) ** 2
        optimal = float(np.sum(singular_values[:n_components] ** 2))
        return submitted <= optimal + 1e-6 * max(1.0, optimal)
    except Exception:
        return False

