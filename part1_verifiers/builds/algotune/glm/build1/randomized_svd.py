import numpy as np

from _validator_utils import finite_array, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("U", "S", "V")):
            return False
        matrix = finite_array(problem["matrix"])
        n_components = int(problem["n_components"])
        U = finite_array(solution["U"])
        S = finite_array(solution["S"])
        V = finite_array(solution["V"])
        if matrix is None or U is None or S is None or V is None:
            return False
        if matrix.ndim != 2 or n_components <= 0 or n_components > min(matrix.shape):
            return False
        if U.shape != (matrix.shape[0], n_components) or S.shape != (n_components,) or V.shape != (matrix.shape[1], n_components):
            return False
        if np.any(S < -1e-10) or np.any(np.diff(S) > 1e-8 * max(1.0, float(np.max(np.abs(S))))):
            return False
        if not np.allclose(U.T @ U, np.eye(n_components), atol=1e-4, rtol=1e-4):
            return False
        if not np.allclose(V.T @ V, np.eye(n_components), atol=1e-4, rtol=1e-4):
            return False
        reconstruction = U @ np.diag(S) @ V.T
        singular_values = np.linalg.svd(matrix, compute_uv=False)
        optimal_residual = float(np.linalg.norm(singular_values[n_components:]))
        residual = float(np.linalg.norm(matrix - reconstruction))
        tolerance = 0.05 * max(optimal_residual, 1e-12) + 1e-5 * max(1.0, float(np.linalg.norm(matrix)))
        return residual <= optimal_residual + tolerance
    except Exception:
        return False

